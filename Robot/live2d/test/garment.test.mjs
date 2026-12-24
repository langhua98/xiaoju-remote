// 单独做的衣服（outfits/*.glb）：换到底子的骨架上、去掉旧衣服、挪头发
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from 'three';
import { GARMENTS, keepTriangles, dressUp } from '../src/garment.js';

const names = ['Root_M', 'Chest_M', 'Head_M'];
function geo(points, skin, weight) {
  const g = new THREE.BufferGeometry(), n = points.length;
  g.setAttribute('position', new THREE.Float32BufferAttribute(points.flat(), 3));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skin || new Array(n * 4).fill(0), 4));
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weight || points.flatMap(() => [1, 0, 0, 0]), 4));
  g.setIndex(points.map((_, i) => i));
  return g;
}
const tri = (y) => [[0, y, 0], [0.1, y, 0], [0, y + 0.01, 0]];
function base() {
  const root = new THREE.Group(), bones = names.map((n) => { const b = new THREE.Bone(); b.name = n; return b; });
  root.add(bones[0]); bones[0].add(bones[1]); bones[1].add(bones[2]);
  const sk = new THREE.Skeleton(bones), shared = new THREE.MeshStandardMaterial({ name: 'Shared' });
  const add = (name, g, m) => { const o = new THREE.SkinnedMesh(g, m || new THREE.MeshStandardMaterial({ name })); o.name = name; root.add(o); o.bind(sk); return o; };
  add('ClothingUpper', geo(tri(1.2)), shared);
  add('Earring', geo(tri(1.5)), shared);
  add('ClothingLower', geo([...tri(0.5), ...tri(0.9)]));
  add('Hair', geo(tri(1.4)));
  return { root, sk, shared, get: (n) => root.children.find((o) => o.name === n) };
}
function piece(joints = ['Head_M', 'Root_M'], count = 3) {
  const s = new THREE.Group(); s.userData.joints = joints;
  const m = new THREE.Mesh(geo(tri(1.2), [0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0], [0.5, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0.5, 0.5, 0, 0]), new THREE.MeshStandardMaterial({ name: 'Hoodie_Top' }));
  m.name = 'Hoodie_Top'; s.add(m);
  const h = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshStandardMaterial());
  h.geometry.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0.02], 3));
  h.geometry.setAttribute('_vid', new THREE.Uint16BufferAttribute([2], 1));
  h.userData = { offsetFor: 'Hair', count }; s.add(h);
  return s;
}

test('只留满足条件的三角形，用不到的顶点一起去掉', () => {
  const g = keepTriangles(geo([...tri(0.5), ...tri(0.9)]), (x, y) => y < 0.7);
  assert.equal(g.index.count, 3);
  assert.equal(g.attributes.position.count, 3);
  assert.equal(g.attributes.skinWeight.count, 3);
  assert.ok(Math.abs(g.attributes.position.getY(0) - 0.5) < 1e-6);
});

test('换上新衣服：旧上衣没了、裙子只剩鞋袜，新衣服按骨骼名字绑到原来的骨架', () => {
  const b = base(), spec = GARMENTS.hoodie;
  assert.equal(dressUp(b.root, piece(), spec), 1);
  assert.equal(b.get('ClothingUpper'), undefined);
  assert.equal(b.get('ClothingLower').geometry.index.count, 3);
  const top = b.get('Hoodie_Top');
  assert.ok(top.isSkinnedMesh);
  assert.equal(top.skeleton, b.sk);
  assert.deepEqual([...top.geometry.attributes.skinIndex.array].slice(0, 4), [2, 0, 0, 0]);   // Head_M 是 2 号，Root_M 是 0 号；没有权重的填 0
});

test('头发只挪存了偏移量的点', () => {
  const b = base(); dressUp(b.root, piece(), GARMENTS.hoodie);
  const p = b.get('Hair').geometry.attributes.position;
  assert.equal(p.getZ(0), 0);
  assert.ok(Math.abs(p.getZ(2) - 0.02) < 1e-6);
});

test('还有别的网格在用的材质不释放', () => {
  const b = base(); let gone = 0; b.shared.addEventListener('dispose', () => gone++);
  dressUp(b.root, piece(), GARMENTS.hoodie);
  assert.equal(gone, 0);
});

test('骨骼或头发对不上：报错，不要穿出一件歪的', () => {
  assert.throws(() => dressUp(base().root, piece(['没有这根']), GARMENTS.hoodie), /骨骼对不上/);
  assert.throws(() => dressUp(base().root, piece(undefined, 99), GARMENTS.hoodie), /头发的顶点数对不上/);
});

test('卫衣文件：三个网格都不超过 3 万个顶点，每个点的权重加起来是 1，材质名不会被当成身体或头发', () => {
  const b = fs.readFileSync(new URL('../' + GARMENTS.hoodie.file, import.meta.url)), n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n);
  const cloth = j.meshes.filter((m) => /^Hoodie_/.test(m.name));
  assert.deepEqual(cloth.map((m) => m.name).sort(), ['Hoodie_Skirt', 'Hoodie_Top', 'Hoodie_Under']);
  for (const m of j.materials) assert.ok(!/Body|Hair|Head|Eyes|^M_/.test(m.name || ''), m.name);
  for (const m of cloth) {
    const at = m.primitives[0].attributes, pos = j.accessors[at.POSITION], w = j.accessors[at.WEIGHTS_0], v = j.bufferViews[w.bufferView];
    assert.ok(pos.count < 30000, m.name + pos.count);
    assert.ok(at._TUCK !== undefined);
    assert.equal(w.componentType, 5126);
    const s = (v.byteOffset || 0) + (w.byteOffset || 0);
    for (let i = 0; i < w.count; i++) { let t = 0; for (let c = 0; c < 4; c++) t += bin.readFloatLE(s + i * 16 + c * 4); assert.ok(Math.abs(t - 1) < 1e-3, `${m.name} 第 ${i} 个点 ${t}`); }
  }
});
