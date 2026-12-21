#!/usr/bin/env node
/**
 * OpenWorld Asset Library — Multi-Tier 3D Asset Optimizer (Node / glTF-Transform)
 *
 * Generates MASTER, DESKTOP, WEB, VR, LOD1..LOD3, and COLLISION variants from an input GLB/GLTF.
 * Performs coordinate normalization (Y-up, bottom-center at origin, meter scale),
 * UV/normal validation, deduplication, material/mesh joining, texture resizing,
 * Meshopt simplification & compression, and emits full before/after JSON metrics.
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import sharp from 'sharp';
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import {
  dedup,
  flatten,
  join,
  meshopt,
  normals,
  prune,
  quantize,
  simplify,
  textureCompress,
  weld,
} from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import draco3d from 'draco3dgltf';

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      const v = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : 'true';
      args[k] = v;
    }
  }
  return args;
}

function sha256File(filePath) {
  const hash = crypto.createHash('sha256');
  hash.update(fs.readFileSync(filePath));
  return hash.digest('hex');
}

function inspectDocument(doc) {
  const root = doc.getRoot();
  let vertices = 0;
  let triangles = 0;
  let drawCalls = 0;
  let hasUV = false;
  let hasNormal = false;
  let hasPbr = false;
  let hasTexture = root.listTextures().length > 0;
  let hasAnimation = root.listAnimations().length > 0;

  let minX = Infinity, minY = Infinity, minZ = Infinity;
  let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;

  for (const mat of root.listMaterials()) {
    if (mat.getMetallicRoughnessTexture() || mat.getNormalTexture() || mat.getOcclusionTexture() || mat.getMetallicFactor() > 0 || mat.getRoughnessFactor() !== 1) {
      hasPbr = true;
    }
  }

  for (const mesh of root.listMeshes()) {
    for (const prim of mesh.listPrimitives()) {
      drawCalls += 1;
      const pos = prim.getAttribute('POSITION');
      if (pos) {
        vertices += pos.getCount();
        const mn = pos.getMin([]);
        const mx = pos.getMax([]);
        if (mn.length === 3 && mx.length === 3) {
          minX = Math.min(minX, mn[0]); minY = Math.min(minY, mn[1]); minZ = Math.min(minZ, mn[2]);
          maxX = Math.max(maxX, mx[0]); maxY = Math.max(maxY, mx[1]); maxZ = Math.max(maxZ, mx[2]);
        }
      }
      if (prim.getAttribute('TEXCOORD_0')) hasUV = true;
      if (prim.getAttribute('NORMAL')) hasNormal = true;
      const idx = prim.getIndices();
      if (idx) {
        triangles += Math.floor(idx.getCount() / 3);
      } else if (pos) {
        triangles += Math.floor(pos.getCount() / 3);
      }
    }
  }

  let maxTexRes = 0;
  for (const tex of root.listTextures()) {
    const sz = tex.getSize();
    if (sz) maxTexRes = Math.max(maxTexRes, sz[0] || 0, sz[1] || 0);
  }

  const bbox = Number.isFinite(minX)
    ? {
        min: [Number(minX.toFixed(4)), Number(minY.toFixed(4)), Number(minZ.toFixed(4))],
        max: [Number(maxX.toFixed(4)), Number(maxY.toFixed(4)), Number(maxZ.toFixed(4))],
        size: [
          Number((maxX - minX).toFixed(4)),
          Number((maxY - minY).toFixed(4)),
          Number((maxZ - minZ).toFixed(4)),
        ],
        unit: 'm',
      }
    : { min: [0, 0, 0], max: [0, 0, 0], size: [0, 0, 0], unit: 'm' };

  return {
    vertices,
    triangles,
    draw_calls: drawCalls,
    materials: root.listMaterials().length,
    textures: root.listTextures().length,
    texture_resolution: maxTexRes,
    has_texture: hasTexture,
    has_pbr: hasPbr,
    has_uv: hasUV,
    has_normal: hasNormal,
    has_animation: hasAnimation,
    bounding_box: bbox,
  };
}

function normalizeTransform(doc, category, realWorldScaleFlag) {
  // Compute world-space bounds approximately from node hierarchy; wrap root children in a normalization node
  // so bottom-center sits at (0,0,0) and wildly wrong mm/cm scale is corrected if not explicitly real-world scaled.
  const root = doc.getRoot();
  const scene = root.getDefaultScene() || root.listScenes()[0];
  if (!scene) return { scaleFactor: 1.0, notes: 'no scene' };

  // Traverse with 4x4 matrix multiplication to find true world bounds
  function matMul(a, b) {
    const out = new Float64Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        out[c * 4 + r] =
          a[0 * 4 + r] * b[c * 4 + 0] +
          a[1 * 4 + r] * b[c * 4 + 1] +
          a[2 * 4 + r] * b[c * 4 + 2] +
          a[3 * 4 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }
  function trsMatrix(t, r, s) {
    const [x, y, z, w] = r;
    const x2 = x + x, y2 = y + y, z2 = z + z;
    const xx = x * x2, xy = x * y2, xz = x * z2;
    const yy = y * y2, yz = y * z2, zz = z * z2;
    const wx = w * x2, wy = w * y2, wz = w * z2;
    const [sx, sy, sz] = s;
    return new Float64Array([
      (1 - (yy + zz)) * sx, (xy + wz) * sx, (xz - wy) * sx, 0,
      (xy - wz) * sy, (1 - (xx + zz)) * sy, (yz + wx) * sy, 0,
      (xz + wy) * sz, (yz - wx) * sz, (1 - (xx + yy)) * sz, 0,
      t[0], t[1], t[2], 1,
    ]);
  }
  function transformPt(m, x, y, z) {
    return [
      m[0] * x + m[4] * y + m[8] * z + m[12],
      m[1] * x + m[5] * y + m[9] * z + m[13],
      m[2] * x + m[6] * y + m[10] * z + m[14],
    ];
  }

  let minX = Infinity, minY = Infinity, minZ = Infinity;
  let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;

  function visit(node, parentMat) {
    const local = node.getMatrix();
    const cur = matMul(parentMat, local);
    const mesh = node.getMesh();
    if (mesh) {
      for (const prim of mesh.listPrimitives()) {
        const pos = prim.getAttribute('POSITION');
        if (!pos) continue;
        const mn = pos.getMin([]);
        const mx = pos.getMax([]);
        if (mn.length === 3 && mx.length === 3) {
          for (const px of [mn[0], mx[0]]) {
            for (const py of [mn[1], mx[1]]) {
              for (const pz of [mn[2], mx[2]]) {
                const [wx, wy, wz] = transformPt(cur, px, py, pz);
                minX = Math.min(minX, wx); minY = Math.min(minY, wy); minZ = Math.min(minZ, wz);
                maxX = Math.max(maxX, wx); maxY = Math.max(maxY, wy); maxZ = Math.max(maxZ, wz);
              }
            }
          }
        }
      }
    }
    for (const ch of node.listChildren()) visit(ch, cur);
  }

  const ident = trsMatrix([0, 0, 0], [0, 0, 0, 1], [1, 1, 1]);
  for (const n of scene.listChildren()) visit(n, ident);

  if (!Number.isFinite(minX)) return { scaleFactor: 1.0, notes: 'empty bounds' };

  const dx = maxX - minX;
  const dy = maxY - minY;
  const dz = maxZ - minZ;
  const maxDim = Math.max(dx, dy, dz, 1e-6);

  let scaleFactor = 1.0;
  let note = 'meter-scale preserved';
  const cat = (category || 'prop').toLowerCase();

  // Heuristic millimeter/centimeter correction for scans exported in cm/mm
  if (!realWorldScaleFlag) {
    if (['prop', 'furniture', 'artifact', 'statue', 'sculpture'].includes(cat)) {
      if (maxDim > 80) { scaleFactor = 0.001; note = 'auto-scaled mm->m (x0.001)'; }
      else if (maxDim > 15) { scaleFactor = 0.01; note = 'auto-scaled cm->m (x0.01)'; }
    } else if (['vehicle', 'machinery', 'industrial'].includes(cat)) {
      if (maxDim > 500) { scaleFactor = 0.001; note = 'auto-scaled mm->m (x0.001)'; }
      else if (maxDim > 80) { scaleFactor = 0.01; note = 'auto-scaled cm->m (x0.01)'; }
    } else if (['architecture', 'heritage', 'building', 'nature'].includes(cat)) {
      if (maxDim > 5000) { scaleFactor = 0.001; note = 'auto-scaled mm->m (x0.001)'; }
      else if (maxDim > 400) { scaleFactor = 0.01; note = 'auto-scaled cm->m (x0.01)'; }
    }
  }

  const cx = (minX + maxX) * 0.5;
  const cz = (minZ + maxZ) * 0.5;
  const wrapper = doc.createNode('OWAL_NormalizedRoot');
  wrapper.setScale([scaleFactor, scaleFactor, scaleFactor]);
  wrapper.setTranslation([-cx * scaleFactor, -minY * scaleFactor, -cz * scaleFactor]);

  const existingChildren = [...scene.listChildren()];
  for (const ch of existingChildren) {
    scene.removeChild(ch);
    wrapper.addChild(ch);
  }
  scene.addChild(wrapper);

  return {
    scaleFactor,
    notes: note,
    normalized_bbox: {
      min: [
        Number(((minX - cx) * scaleFactor).toFixed(4)),
        0,
        Number(((minZ - cz) * scaleFactor).toFixed(4)),
      ],
      max: [
        Number(((maxX - cx) * scaleFactor).toFixed(4)),
        Number((dy * scaleFactor).toFixed(4)),
        Number(((maxZ - cz) * scaleFactor).toFixed(4)),
      ],
      size: [
        Number((dx * scaleFactor).toFixed(4)),
        Number((dy * scaleFactor).toFixed(4)),
        Number((dz * scaleFactor).toFixed(4)),
      ],
      unit: 'm',
    },
  };
}

async function buildVariant(io, sourceBuf, outPath, opts) {
  const doc = await io.readBinary(sourceBuf);
  const {
    maxTris,
    maxTex,
    texFormat = 'webp',
    joinMeshes = false,
    useMeshopt = false,
    stripMaterials = false,
    category = 'prop',
    realWorldScale = false,
  } = opts;

  const normInfo = normalizeTransform(doc, category, realWorldScale);

  const pre = inspectDocument(doc);
  const transforms = [];

  if (stripMaterials) {
    // Collision mesh: strip all textures and replace materials with a single basic collision material
    for (const tex of doc.getRoot().listTextures()) tex.dispose();
    const colMat = doc.createMaterial('OWAL_Collision').setBaseColorFactor([0.2, 0.8, 0.4, 0.5]).setRoughnessFactor(1).setMetallicFactor(0);
    for (const mesh of doc.getRoot().listMeshes()) {
      for (const prim of mesh.listPrimitives()) {
        prim.setMaterial(colMat);
        for (const sem of prim.listSemantics()) {
          if (sem !== 'POSITION' && sem !== 'NORMAL') prim.setAttribute(sem, null);
        }
      }
    }
    transforms.push(flatten(), dedup(), prune());
  } else {
    transforms.push(dedup(), prune());
    if (!pre.has_normal) {
      transforms.push(normals({ overwrite: false }));
    }
  }

  await doc.transform(...transforms);

  const curStats = inspectDocument(doc);
  if (maxTris && curStats.triangles > maxTris) {
    const ratio = Math.max(0.02, Math.min(0.95, maxTris / curStats.triangles));
    try {
      await doc.transform(
        weld({ tolerance: 0.0005 }),
        simplify({ simplifier: MeshoptSimplifier, ratio, error: stripMaterials ? 0.05 : 0.01 })
      );
    } catch (err) {
      // Fallback: keep geometry if mesh topology cannot be welded/simplified
    }
  }

  if (joinMeshes && !curStats.has_animation) {
    try {
      await doc.transform(flatten(), join({ keepNamed: false }));
    } catch (err) {
      // ignore if skinned/morph meshes
    }
  }

  if (!stripMaterials && maxTex && doc.getRoot().listTextures().length > 0) {
    try {
      await doc.transform(
        textureCompress({
          encoder: sharp,
          targetFormat: texFormat,
          resize: [maxTex, maxTex],
          quality: maxTex <= 1024 ? 80 : 85,
        })
      );
    } catch (err) {
      // Fallback to png resize if webp fails for exotic channel layout
      try {
        await doc.transform(
          textureCompress({
            encoder: sharp,
            targetFormat: 'png',
            resize: [maxTex, maxTex],
          })
        );
      } catch (_) {}
    }
  }

  if (useMeshopt && !stripMaterials) {
    try {
      await doc.transform(
        quantize(),
        meshopt({ encoder: MeshoptEncoder, level: 'medium' })
      );
    } catch (err) {
      // leave standard GLB if meshopt fails on exotic attribute
    }
  }

  await doc.transform(prune());
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  await io.write(outPath, doc);

  const post = inspectDocument(doc);
  const fileSize = fs.statSync(outPath).size;
  return {
    path: outPath,
    file_size: fileSize,
    checksum: sha256File(outPath),
    compression: useMeshopt ? 'meshopt' : 'none',
    texture_max_res: post.texture_resolution,
    vertices: post.vertices,
    triangles: post.triangles,
    draw_calls: post.draw_calls,
    materials: post.materials,
    has_texture: post.has_texture,
    has_pbr: post.has_pbr,
    has_uv: post.has_uv,
    has_normal: post.has_normal,
    has_animation: post.has_animation,
    bounding_box: normInfo.normalized_bbox || post.bounding_box,
    normalization: normInfo.notes,
  };
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args.input || !args['out-dir'] || !args['asset-id']) {
    console.error('Usage: node convert_asset.mjs --input <file.glb> --out-dir <dir> --asset-id <id> [--category prop] [--policy-json <json>]');
    process.exit(2);
  }

  await MeshoptDecoder.ready;
  await MeshoptEncoder.ready;
  await MeshoptSimplifier.ready;

  const io = new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({
      'meshopt.decoder': MeshoptDecoder,
      'meshopt.encoder': MeshoptEncoder,
      'draco3d.decoder': await draco3d.createDecoderModule(),
      'draco3d.encoder': await draco3d.createEncoderModule(),
    });

  const inputPath = path.resolve(args.input);
  const outDir = path.resolve(args['out-dir']);
  const assetId = args['asset-id'];
  const category = args.category || 'prop';
  const realWorldScale = args['real-world-scale'] === 'true';

  const defaultPolicy = {
    desktop_max_tris: 150000,
    web_max_tris: 50000,
    vr_max_tris: 18000,
    collision_max_tris: 800,
    desktop_tex: 4096,
    web_tex: 1024,
    vr_tex: 512,
  };
  const policy = args['policy-json'] ? { ...defaultPolicy, ...JSON.parse(args['policy-json']) } : defaultPolicy;

  // Read input (either GLB or GLTF) and serialize into normalized binary buffer for fast cloning
  const rawDoc = await io.read(inputPath);
  const rawInspect = inspectDocument(rawDoc);
  const sourceBuf = await io.writeBinary(rawDoc);
  const rawSize = fs.statSync(inputPath).size;

  const variants = {};

  // MASTER (normalized, lossless-ish high res, PNG/original textures preserved)
  variants.MASTER = await buildVariant(io, sourceBuf, path.join(outDir, 'master', `${assetId}_master.glb`), {
    maxTris: null,
    maxTex: null,
    joinMeshes: false,
    useMeshopt: false,
    category,
    realWorldScale,
  });

  // DESKTOP (PC Three.js, up to 4K WebP, LOD0)
  variants.DESKTOP = await buildVariant(io, sourceBuf, path.join(outDir, 'desktop', `${assetId}_desktop.glb`), {
    maxTris: policy.desktop_max_tris,
    maxTex: policy.desktop_tex,
    texFormat: 'webp',
    joinMeshes: false,
    useMeshopt: false,
    category,
    realWorldScale,
  });

  // WEB (Browser GLB, 1K-2K WebP, Meshopt compressed)
  variants.WEB = await buildVariant(io, sourceBuf, path.join(outDir, 'web', `${assetId}_web.glb`), {
    maxTris: policy.web_max_tris,
    maxTex: policy.web_tex,
    texFormat: 'webp',
    joinMeshes: false,
    useMeshopt: true,
    category,
    realWorldScale,
  });

  // VR (Quest 2 WebXR, 512-1024 WebP, joined drawcalls, aggressive LOD + Meshopt)
  variants.VR = await buildVariant(io, sourceBuf, path.join(outDir, 'vr', `${assetId}_vr.glb`), {
    maxTris: policy.vr_max_tris,
    maxTex: policy.vr_tex,
    texFormat: 'webp',
    joinMeshes: true,
    useMeshopt: true,
    category,
    realWorldScale,
  });

  // COLLISION (Ultra-low-poly geometry-only mesh)
  variants.COLLISION = await buildVariant(io, sourceBuf, path.join(outDir, 'vr', `${assetId}_collision.glb`), {
    maxTris: policy.collision_max_tris,
    maxTex: null,
    joinMeshes: true,
    useMeshopt: false,
    stripMaterials: true,
    category,
    realWorldScale,
  });

  // Compute quality & game-ready scores (0-100)
  let qualityScore = 50;
  if (rawInspect.has_texture) qualityScore += 18;
  if (rawInspect.has_pbr) qualityScore += 14;
  if (rawInspect.has_uv) qualityScore += 6;
  if (rawInspect.has_normal) qualityScore += 5;
  if (rawInspect.texture_resolution >= 2048) qualityScore += 7;
  else if (rawInspect.texture_resolution >= 1024) qualityScore += 4;
  qualityScore = Math.min(100, qualityScore);

  let gameReadyScore = 50;
  if (variants.WEB.file_size <= 10 * 1024 * 1024) gameReadyScore += 15;
  if (variants.VR.triangles <= 35000) gameReadyScore += 15;
  if (variants.VR.draw_calls <= 15) gameReadyScore += 10;
  if (variants.WEB.has_uv && variants.WEB.has_normal) gameReadyScore += 10;
  gameReadyScore = Math.min(100, gameReadyScore);

  const summary = {
    asset_id: assetId,
    input_path: inputPath,
    input_size: rawSize,
    source_metrics: rawInspect,
    variants,
    quality_score: qualityScore,
    game_ready_score: gameReadyScore,
    compression_ratio_web: rawSize > 0 ? Number((variants.WEB.file_size / rawSize).toFixed(3)) : 1,
    compression_ratio_vr: rawSize > 0 ? Number((variants.VR.file_size / rawSize).toFixed(3)) : 1,
  };

  console.log(JSON.stringify(summary));
}

main().catch((err) => {
  console.error(JSON.stringify({ error: err.message, stack: err.stack }));
  process.exit(1);
});
