// 卡通材质的「深度后退」：衣服只有自带 _tuck 数据才后退，原来的衣服和皮肤不变
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { applyToon, TOON } from '../src/toon.js';

function mesh(matName, tuck) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 1, 0, 0, 0, 1, 0], 3));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(new Array(12).fill(0), 4));
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0], 4));
  if (tuck) g.setAttribute('_tuck', new THREE.Float32BufferAttribute(tuck, 1));
  const m = new THREE.SkinnedMesh(g, new THREE.MeshStandardMaterial({ name: matName }));
  const bone = new THREE.Bone(); bone.name = 'Root_M';
  m.add(bone); m.bind(new THREE.Skeleton([bone]));
  const root = new THREE.Group(); root.add(m);
  return { m, root };
}

test('自带后退数据的衣服：正常画和描边都按数据后退（单位米）', () => {
  const { m, root } = mesh('Hoodie_Top', [0, 0.03, 0.06]);
  const { outlines } = applyToon(root, { outline: 1, shadow: false });
  assert.equal(outlines.length, 1);
  for (const x of [m, ...outlines]) { assert.equal(x.material.defines.TUCK, 1); assert.equal(x.material.uniforms.uTuck.value, 1); }
  assert.deepEqual([...m.geometry.attributes.aTuck.array].map((v) => +v.toFixed(3)), [0, 0.03, 0.06]);
});

test('原来的衣服没有这份数据：不后退', () => {
  const { m, root } = mesh('Yuki_Outfit_01_ClothingUpper');
  const { outlines } = applyToon(root, { outline: 1, shadow: false });
  for (const x of [m, ...outlines]) assert.equal(x.material.defines.TUCK, undefined);
});

test('皮肤照旧按骨骼后退 TOON.tuck', () => {
  const { m, root } = mesh('Yuki_Body_mat');
  applyToon(root, { outline: 0, shadow: false });
  assert.equal(m.material.defines.TUCK, 1);
  assert.equal(m.material.uniforms.uTuck.value, TOON.tuck);
  assert.equal(m.geometry.attributes.aTuck.array[0], 1);
});
