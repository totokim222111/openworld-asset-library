#!/usr/bin/env node
/**
 * Decode a B3DM-embedded glTF/GLB that uses KHR_draco_mesh_compression, EXT_texture_webp,
 * and/or CESIUM_RTC into a clean standard upright Y-up GLB with PNG/JPEG textures.
 *
 * Usage: node converters/decode_b3dm_glb.mjs <input_raw.glb> <output_clean.glb>
 */
import fs from 'node:fs';
import sharp from 'sharp';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { textureCompress } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';

const [,, inPath, outPath] = process.argv;
if (!inPath || !outPath) {
  console.error('Usage: node decode_b3dm_glb.mjs <in.glb> <out.glb>');
  process.exit(1);
}

// Read GLB binary and strip unsupported CESIUM_RTC from extensionsRequired while extracting its center
const raw = fs.readFileSync(inPath);
const jsonLen = raw.readUInt32LE(12);
const jsonStr = raw.subarray(20, 20 + jsonLen).toString('utf8').replace(/\0+$/, '');
const gj = JSON.parse(jsonStr);

let rtcCenter = null;
if (gj.extensions && gj.extensions.CESIUM_RTC && Array.isArray(gj.extensions.CESIUM_RTC.center)) {
  rtcCenter = gj.extensions.CESIUM_RTC.center.map(Number);
}
if (Array.isArray(gj.extensionsRequired)) {
  gj.extensionsRequired = gj.extensionsRequired.filter((e) => e !== 'CESIUM_RTC');
}
if (Array.isArray(gj.extensionsUsed)) {
  gj.extensionsUsed = gj.extensionsUsed.filter((e) => e !== 'CESIUM_RTC');
}
if (gj.extensions) {
  delete gj.extensions.CESIUM_RTC;
  if (Object.keys(gj.extensions).length === 0) delete gj.extensions;
}

// Re-pack patched JSON chunk aligned to 4 bytes
let newJsonBuf = Buffer.from(JSON.stringify(gj), 'utf8');
const pad = (4 - (newJsonBuf.length % 4)) % 4;
if (pad > 0) newJsonBuf = Buffer.concat([newJsonBuf, Buffer.alloc(pad, 0x20)]);
const binTail = raw.subarray(20 + jsonLen);
const header = Buffer.alloc(20);
header.write('glTF', 0, 'ascii');
header.writeUInt32LE(2, 4);
header.writeUInt32LE(20 + newJsonBuf.length + binTail.length, 8);
header.writeUInt32LE(newJsonBuf.length, 12);
header.writeUInt32LE(0x4e4f534a, 16); // JSON
const patchedGlb = Buffer.concat([header, newJsonBuf, binTail]);

const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({
    'draco3d.decoder': await draco3d.createDecoderModule(),
    'draco3d.encoder': await draco3d.createEncoderModule(),
  });

const doc = await io.readBinary(new Uint8Array(patchedGlb));

// Strip Draco extension from output so trimesh/Blender read uncompressed geometry natively
for (const ext of doc.getRoot().listExtensionsUsed()) {
  if (ext.extensionName === 'KHR_draco_mesh_compression' || ext.extensionName === 'EXT_texture_webp') {
    ext.dispose();
  }
}

// Convert any WebP textures into standard JPEG/PNG so Blender Cycles & trimesh render all LoD2 building facades
await doc.transform(
  textureCompress({
    encoder: sharp,
    targetFormat: 'jpeg',
    resize: [2048, 2048],
    quality: 88,
  })
);

await io.write(outPath, doc);
console.log(JSON.stringify({ ok: true, rtc_center: rtcCenter, meshes: doc.getRoot().listMeshes().length, textures: doc.getRoot().listTextures().length }));
