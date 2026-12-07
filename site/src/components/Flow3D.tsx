"use client";

import { Canvas } from "@react-three/fiber";
import { Html, Line, OrbitControls, RoundedBox } from "@react-three/drei";
import { useMemo, useRef, useState, type ElementRef } from "react";
import * as THREE from "three";
import type { FlowEdge, FlowNode, NodeKind } from "@/content/explainers";

type Props = {
  title: string;
  nodes: FlowNode[];
  edges: FlowEdge[];
  caption: string;
};

const COLOR: Record<NodeKind, string> = {
  input: "#5b625e",
  action: "#e6ebe8",
  gate: "#9aa39e",
  output: "#3b4441",
};

const KIND_WORD: Record<NodeKind, string> = {
  input: "Start",
  action: "Step",
  gate: "Check",
  output: "Result",
};

const COLUMN = 2.7;
const ROW = 1.9;

/** Column from `step`, row from `lane` (negative lanes sit above the main path). */
function layout(nodes: FlowNode[]): Map<string, THREE.Vector3> {
  const steps = nodes.map((n) => n.step);
  const mid = (Math.min(...steps) + Math.max(...steps)) / 2;
  const out = new Map<string, THREE.Vector3>();
  nodes.forEach((n, i) => {
    // A small, fixed depth offset per node gives the diagram some depth without overlap.
    const depth = ((i * 37) % 5 - 2) * 0.45;
    out.set(n.id, new THREE.Vector3((n.step - mid) * COLUMN, -n.lane * ROW, depth));
  });
  return out;
}

function Arrow({ from, to }: { from: THREE.Vector3; to: THREE.Vector3 }) {
  const dir = useMemo(() => to.clone().sub(from).normalize(), [from, to]);
  const quaternion = useMemo(
    () => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir),
    [dir],
  );
  // The head sits just short of the target box so it is not hidden inside it.
  const tip = useMemo(() => to.clone().sub(dir.clone().multiplyScalar(1.05)), [to, dir]);
  return (
    <mesh position={tip} quaternion={quaternion}>
      <coneGeometry args={[0.13, 0.28, 14]} />
      <meshStandardMaterial color="#8a938e" />
    </mesh>
  );
}

function Scene({
  nodes,
  edges,
  selected,
  onSelect,
}: {
  nodes: FlowNode[];
  edges: FlowEdge[];
  selected: string;
  onSelect: (id: string) => void;
}) {
  const pos = useMemo(() => layout(nodes), [nodes]);
  return (
    <>
      <ambientLight intensity={0.9} />
      <directionalLight position={[6, 10, 8]} intensity={1.1} />
      <directionalLight position={[-8, -4, -6]} intensity={0.35} />

      {edges.map((e) => {
        const a = pos.get(e.from);
        const b = pos.get(e.to);
        if (!a || !b) return null;
        const mid = a.clone().add(b).multiplyScalar(0.5);
        return (
          <group key={`${e.from}-${e.to}`}>
            <Line points={[a, b]} color="#8a938e" lineWidth={1.4} />
            <Arrow from={a} to={b} />
            {e.label ? (
              <Html position={mid} center style={{ pointerEvents: "none" }}>
                <span className="flow-edge">{e.label}</span>
              </Html>
            ) : null}
          </group>
        );
      })}

      {nodes.map((n) => {
        const p = pos.get(n.id);
        if (!p) return null;
        const isSel = n.id === selected;
        return (
          <group key={n.id} position={p}>
            <RoundedBox
              args={[2.1, 0.86, 0.55]}
              radius={0.14}
              smoothness={4}
              scale={isSel ? 1.08 : 1}
              onClick={(ev) => {
                ev.stopPropagation();
                onSelect(n.id);
              }}
              onPointerOver={() => {
                document.body.style.cursor = "pointer";
              }}
              onPointerOut={() => {
                document.body.style.cursor = "";
              }}
            >
              <meshStandardMaterial
                color={COLOR[n.kind]}
                emissive={isSel ? COLOR[n.kind] : "#000000"}
                emissiveIntensity={isSel ? 0.35 : 0}
                roughness={0.55}
                metalness={0.05}
              />
            </RoundedBox>
            <Html center distanceFactor={15} style={{ pointerEvents: "none" }}>
              <div className={`flow-label${isSel ? " is-selected" : ""}`}>
                <span className="flow-kind">{KIND_WORD[n.kind]}</span>
                {n.label}
              </div>
            </Html>
          </group>
        );
      })}
    </>
  );
}

export default function Flow3D({ title, nodes, edges, caption }: Props) {
  const ordered = useMemo(() => [...nodes].sort((a, b) => a.step - b.step || a.lane - b.lane), [nodes]);
  const [selected, setSelected] = useState<string>(ordered[0]?.id ?? "");
  const [spin, setSpin] = useState(() =>
    typeof window !== "undefined" ? !window.matchMedia("(prefers-reduced-motion: reduce)").matches : false,
  );
  const controls = useRef<ElementRef<typeof OrbitControls> | null>(null);

  const pos = useMemo(() => layout(nodes), [nodes]);
  const box = useMemo(() => {
    const min = new THREE.Vector3(Infinity, Infinity, Infinity);
    const max = new THREE.Vector3(-Infinity, -Infinity, -Infinity);
    pos.forEach((p) => {
      min.min(p);
      max.max(p);
    });
    return { min, max, center: min.clone().add(max).multiplyScalar(0.5), span: max.x - min.x + max.y - min.y };
  }, [pos]);

  const cam: [number, number, number] = [
    box.center.x,
    box.center.y + 2.2,
    box.center.z + Math.max(11, box.span * 0.55),
  ];
  const target: [number, number, number] = [box.center.x, box.center.y, box.center.z];
  const current = nodes.find((n) => n.id === selected) ?? ordered[0];

  return (
    <div className="flow3d" aria-label={`${title}: 3D flow diagram. The step list below gives the same content.`}>
      <div className="flow3d-stage">
        <Canvas
          camera={{ position: cam, fov: 38 }}
          dpr={[1, 2]}
        >
          <Scene nodes={nodes} edges={edges} selected={selected} onSelect={setSelected} />
          <OrbitControls
            ref={controls}
            target={target}
            enableDamping
            dampingFactor={0.08}
            autoRotate={spin}
            autoRotateSpeed={0.5}
            minDistance={6}
            maxDistance={60}
          />
        </Canvas>
        <div className="flow3d-controls">
          <button type="button" onClick={() => setSpin((s) => !s)} aria-pressed={spin}>
            {spin ? "Pause rotation" : "Rotate"}
          </button>
          <button
            type="button"
            onClick={() => {
              controls.current?.reset();
            }}
          >
            Reset view
          </button>
        </div>
        <p className="flow3d-hint">Drag to orbit, scroll to zoom, click a block to read it.</p>
      </div>

      <div className="flow3d-detail" aria-live="polite">
        {current ? (
          <>
            <p className="flow-kind-line">
              {KIND_WORD[current.kind]} &middot; <span className="flow-swatch" style={{ background: COLOR[current.kind] }} /> {current.kind}
            </p>
            <h3>{current.label}</h3>
            <p>{current.detail}</p>
          </>
        ) : null}
      </div>

      <ol className="flow3d-steps" aria-label={`${title} steps`}>
        {ordered.map((n) => (
          <li key={n.id}>
            <button
              type="button"
              className={n.id === selected ? "is-current" : undefined}
              aria-pressed={n.id === selected}
              onClick={() => setSelected(n.id)}
            >
              <span className="flow-swatch" style={{ background: COLOR[n.kind] }} aria-hidden="true" />
              {n.label}
            </button>
          </li>
        ))}
      </ol>
      <p className="flow3d-caption">{caption}</p>
    </div>
  );
}

