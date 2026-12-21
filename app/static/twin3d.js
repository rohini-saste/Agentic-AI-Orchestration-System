import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const STATUS_COLORS = {
  HEALTHY: 0x10b981,
  WARNING: 0xf59e0b,
  CRITICAL: 0xef4444,
  STOPPED: 0x64748b,
  MAINTENANCE: 0xf59e0b,
};

export class FactoryTwin3D {
  constructor(containerEl, labelsEl, onSelectMachine) {
    this.container = containerEl;
    this.labelsEl = labelsEl;
    this.onSelectMachine = onSelectMachine;
    this.machineMeshes = new Map();
    this.machineBeacons = new Map();
    this.machineData = new Map();
    this.labelEls = new Map();
    this.conveyorBelts = [];
    this.robotTarget = new THREE.Vector3(0, 0, 11);

    this._initScene();
    this._buildFloorAndLines();
    this._buildRobot();
    this._bindEvents();
    this._animate();
  }

  _initScene() {
    const w = this.container.clientWidth || 720;
    const h = this.container.clientHeight || 420;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xeef2f6);
    this.scene.fog = new THREE.FogExp2(0xeef2f6, 0.01);

    this.camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 200);
    this.camera.position.set(16, 17, 21);

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.container.insertBefore(this.renderer.domElement, this.container.firstChild);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.target.set(0, 0.5, 0);
    this.controls.maxPolarAngle = Math.PI / 2.1;

    const hemi = new THREE.HemisphereLight(0xdbeafe, 0x0f172a, 0.9);
    this.scene.add(hemi);

    const dir = new THREE.DirectionalLight(0xffffff, 1.15);
    dir.position.set(14, 24, 16);
    dir.castShadow = true;
    this.scene.add(dir);

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
  }

  _buildFloorAndLines() {
    const floorGeo = new THREE.PlaneGeometry(34, 28);
    const floorMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.9, metalness: 0.05 });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    this.scene.add(floor);

    const grid = new THREE.GridHelper(34, 34, 0xcbd5e1, 0xe2e8f0);
    grid.position.y = 0.01;
    this.scene.add(grid);

    // 3 Production Line conveyor rails
    [-6, 0, 6].forEach((zPos) => {
      const railGeo = new THREE.BoxGeometry(22, 0.18, 1.4);
      const railMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.3, roughness: 0.5 });
      const rail = new THREE.Mesh(railGeo, railMat);
      rail.position.set(0, 0.09, zPos);
      this.scene.add(rail);

      // Animated belt strip
      const beltGeo = new THREE.BoxGeometry(21.6, 0.2, 0.8);
      const beltMat = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.7 });
      const belt = new THREE.Mesh(beltGeo, beltMat);
      belt.position.set(0, 0.11, zPos);
      this.scene.add(belt);
      this.conveyorBelts.push({ mesh: belt, z: zPos, speed: 1.0 });
    });
  }

  _buildRobot() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(
      new THREE.BoxGeometry(1.1, 0.55, 1.4),
      new THREE.MeshStandardMaterial({ color: 0x76b900, metalness: 0.4, roughness: 0.3 })
    );
    body.position.y = 0.35;
    group.add(body);

    const mast = new THREE.Mesh(
      new THREE.CylinderGeometry(0.12, 0.16, 0.75, 12),
      new THREE.MeshStandardMaterial({ color: 0x94a3b8 })
    );
    mast.position.y = 0.9;
    group.add(mast);

    const sensorHead = new THREE.Mesh(
      new THREE.SphereGeometry(0.22, 16, 12),
      new THREE.MeshStandardMaterial({ color: 0x06b6d4, emissive: 0x06b6d4, emissiveIntensity: 0.6 })
    );
    sensorHead.position.y = 1.32;
    group.add(sensorHead);

    group.position.copy(this.robotTarget);
    this.robotGroup = group;
    this.scene.add(group);

    const botLbl = document.createElement('div');
    botLbl.className = 'twin-label';
    botLbl.style.borderColor = '#76b900';
    botLbl.style.color = '#a3e635';
    botLbl.textContent = '🤖 FM-BOT-01';
    this.labelsEl.appendChild(botLbl);
    this.robotLabelEl = botLbl;
  }

  resetCamera() {
    this.camera.position.set(16, 17, 21);
    this.controls.target.set(0, 0.5, 0);
    this.controls.update();
  }

  _createMachineGroup(m) {
    const group = new THREE.Group();
    const mat = new THREE.MeshStandardMaterial({
      color: STATUS_COLORS[m.status] || 0x10b981,
      metalness: 0.35,
      roughness: 0.4,
    });
    const darkMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.6, roughness: 0.4 });

    if (m.machine_type === 'cnc_mill') {
      const base = new THREE.Mesh(new THREE.BoxGeometry(2.1, 1.4, 1.9), mat);
      base.position.y = 0.7;
      const spindle = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.9, 12), darkMat);
      spindle.position.y = 1.75;
      group.add(base, spindle);
    } else if (m.machine_type === 'robotic_arm') {
      const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.7, 0.7, 16), darkMat);
      ped.position.y = 0.35;
      const arm1 = new THREE.Mesh(new THREE.BoxGeometry(0.35, 1.3, 0.35), mat);
      arm1.position.set(0, 1.2, 0);
      arm1.rotation.z = 0.25;
      const arm2 = new THREE.Mesh(new THREE.BoxGeometry(0.25, 1.0, 0.25), mat);
      arm2.position.set(-0.35, 1.9, 0);
      arm2.rotation.z = -0.8;
      group.add(ped, arm1, arm2);
    } else if (m.machine_type === 'hydraulic_press') {
      const frame = new THREE.Mesh(new THREE.BoxGeometry(2.0, 2.3, 1.7), darkMat);
      frame.position.y = 1.15;
      const ram = new THREE.Mesh(new THREE.BoxGeometry(1.3, 1.0, 1.2), mat);
      ram.position.y = 1.0;
      group.add(frame, ram);
    } else if (m.machine_type === 'vision_camera') {
      const arch = new THREE.Mesh(new THREE.BoxGeometry(1.5, 1.8, 1.6), darkMat);
      arch.position.y = 0.9;
      const cam = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.4, 0.5, 16), mat);
      cam.position.y = 2.0;
      group.add(arch, cam);
    } else {
      // Conveyor
      const unit = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.75, 1.5), mat);
      unit.position.y = 0.45;
      group.add(unit);
    }

    // Floating warning beacon
    const beaconMat = new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xef4444,
      emissiveIntensity: 0.9,
      transparent: true,
      opacity: 0.9,
    });
    const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.24, 16, 12), beaconMat);
    beacon.position.y = 2.75;
    beacon.visible = false;
    group.add(beacon);

    const [x, y, z] = m.position_3d;
    group.position.set(x, y, z);
    group.userData = { machineId: m.machine_id };
    group.traverse((child) => {
      if (child.isMesh) child.userData.machineId = m.machine_id;
    });

    this.scene.add(group);
    this.machineMeshes.set(m.machine_id, { group, statusMat: mat });
    this.machineBeacons.set(m.machine_id, beacon);

    const lbl = document.createElement('div');
    lbl.className = 'twin-label';
    lbl.textContent = m.machine_id;
    this.labelsEl.appendChild(lbl);
    this.labelEls.set(m.machine_id, lbl);
  }

  updateSnapshot(factorySnapshot) {
    if (!factorySnapshot || !factorySnapshot.machines) return;

    for (const m of factorySnapshot.machines) {
      this.machineData.set(m.machine_id, m);
      if (!this.machineMeshes.has(m.machine_id)) {
        this._createMachineGroup(m);
      }
      const entry = this.machineMeshes.get(m.machine_id);
      const color = STATUS_COLORS[m.status] || STATUS_COLORS.HEALTHY;
      entry.statusMat.color.setHex(color);
      if (m.status === 'CRITICAL') {
        entry.statusMat.emissive.setHex(0x7f1d1d);
      } else if (m.status === 'WARNING') {
        entry.statusMat.emissive.setHex(0x78350f);
      } else {
        entry.statusMat.emissive.setHex(0x000000);
      }

      const beacon = this.machineBeacons.get(m.machine_id);
      if (beacon) {
        beacon.visible = m.status === 'CRITICAL' || m.status === 'WARNING';
        beacon.material.color.setHex(m.status === 'CRITICAL' ? 0xef4444 : 0xf59e0b);
        beacon.material.emissive.setHex(m.status === 'CRITICAL' ? 0xef4444 : 0xf59e0b);
      }

      const lbl = this.labelEls.get(m.machine_id);
      if (lbl) {
        if (m.status === 'CRITICAL' || m.status === 'WARNING') {
          lbl.classList.add('alert');
          lbl.textContent = `${m.machine_id} • ${m.status}`;
        } else {
          lbl.classList.remove('alert');
          lbl.textContent = m.machine_id;
        }
      }
    }

    if (factorySnapshot.robot && factorySnapshot.robot.position) {
      const [rx, ry, rz] = factorySnapshot.robot.position;
      this.robotTarget.set(rx, ry, rz);
    }
  }

  _bindEvents() {
    window.addEventListener('resize', () => {
      const w = this.container.clientWidth;
      const h = this.container.clientHeight;
      if (!w || !h) return;
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(w, h);
    });

    this.renderer.domElement.addEventListener('click', (ev) => {
      const rect = this.renderer.domElement.getBoundingClientRect();
      this.pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects(this.scene.children, true);
      for (const hit of hits) {
        const mId = hit.object.userData?.machineId;
        if (mId) {
          this.onSelectMachine(mId);
          break;
        }
      }
    });
  }

  _updateLabels() {
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    const v = new THREE.Vector3();
    for (const [mId, entry] of this.machineMeshes.entries()) {
      const lbl = this.labelEls.get(mId);
      if (!lbl) continue;
      v.copy(entry.group.position);
      v.y += 2.6;
      v.project(this.camera);
      if (v.z > 1) {
        lbl.style.display = 'none';
      } else {
        lbl.style.display = 'block';
        lbl.style.left = `${(v.x * 0.5 + 0.5) * w}px`;
        lbl.style.top = `${(-v.y * 0.5 + 0.5) * h}px`;
      }
    }

    if (this.robotGroup && this.robotLabelEl) {
      v.copy(this.robotGroup.position);
      v.y += 1.9;
      v.project(this.camera);
      if (v.z > 1) {
        this.robotLabelEl.style.display = 'none';
      } else {
        this.robotLabelEl.style.display = 'block';
        this.robotLabelEl.style.left = `${(v.x * 0.5 + 0.5) * w}px`;
        this.robotLabelEl.style.top = `${(-v.y * 0.5 + 0.5) * h}px`;
      }
    }
  }

  _animate() {
    requestAnimationFrame(() => this._animate());
    const t = performance.now() * 0.004;

    // Pulse warning/critical beacons
    for (const beacon of this.machineBeacons.values()) {
      if (beacon.visible) {
        const s = 1.0 + 0.35 * Math.sin(t * 2.2);
        beacon.scale.setScalar(s);
      }
    }

    // Smoothly move mobile maintenance robot FM-BOT-01
    if (this.robotGroup) {
      this.robotGroup.position.lerp(this.robotTarget, 0.05);
    }

    this.controls.update();
    this._updateLabels();
    this.renderer.render(this.scene, this.camera);
  }
}
