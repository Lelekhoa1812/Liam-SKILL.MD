"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { Float, Line, RoundedBox } from "@react-three/drei";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";

// One card per skill in the library. The ring turns slowly and lights one card at a time.
const COUNT = 29;
const RADIUS = 3.2;
const LIGHT_EVERY = 0.9; // seconds each card stays lit
const LIT_SCALE = 1.28;

type Palette = { card: string; lit: string; litEmissive: string; line: string; core: string; wire: string };

const DARK: Palette = { card: "#9aa39e", lit: "#f1f4f2", litEmissive: "#f1f4f2", line: "#5b625e", core: "#1d2321", wire: "#f1f4f2" };
const LIGHT: Palette = { card: "#6f7873", lit: "#161815", litEmissive: "#161815", line: "#8a938e", core: "#e3e8e5", wire: "#161815" };

function usePalette(): Palette {
  const [light, setLight] = useState(false);
  useEffect(() => {
    const root = document.documentElement;
    const sync = () => setLight(root.dataset.theme === "light");
    sync();
    const observer = new MutationObserver(sync);
    observer.observe(root, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);
  return light ? LIGHT : DARK;
}

function Ring({ still, palette }: { still: boolean; palette: Palette }) {
  const ring = useRef<THREE.Group>(null);
  const cards = useRef<(THREE.Group | null)[]>([]);
  const mats = useRef<(THREE.MeshStandardMaterial | null)[]>([]);

  const slots = useMemo(
    () =>
      Array.from({ length: COUNT }, (_, i) => {
        const angle = (i / COUNT) * Math.PI * 2;
        // A gentle wave in height makes the ring read as a 3D band, not a flat disc.
        const y = Math.sin(angle * 2) * 0.6;
        return {
          angle,
          position: [Math.sin(angle) * RADIUS, y, Math.cos(angle) * RADIUS] as [number, number, number],
        };
      }),
    [],
  );

  const outline = useMemo(() => {
    const points: [number, number, number][] = [];
    for (let i = 0; i <= 120; i += 1) {
      const angle = (i / 120) * Math.PI * 2;
      points.push([Math.sin(angle) * RADIUS, Math.sin(angle * 2) * 0.6, Math.cos(angle) * RADIUS]);
    }
    return points;
  }, []);

  useFrame((state) => {
    const t = state.clock.elapsedTime;
    if (ring.current && !still) ring.current.rotation.y = t * 0.14;
    const lit = still ? 0 : Math.floor(t / LIGHT_EVERY) % COUNT;
    cards.current.forEach((group, i) => {
      if (!group) return;
      const target = i === lit ? LIT_SCALE : 1;
      group.scale.setScalar(THREE.MathUtils.lerp(group.scale.x, target, 0.2));
      const mat = mats.current[i];
      if (mat) {
        mat.emissiveIntensity = THREE.MathUtils.lerp(mat.emissiveIntensity, i === lit ? 0.9 : 0, 0.2);
        mat.color.set(i === lit ? palette.lit : palette.card);
        mat.emissive.set(palette.litEmissive);
      }
    });
  });

  return (
    <group ref={ring}>
      <Line points={outline} color={palette.line} lineWidth={1} transparent opacity={0.6} />
      {slots.map((slot, i) => (
        <group
          key={i}
          ref={(g) => {
            cards.current[i] = g;
          }}
          position={slot.position}
          rotation={[0, slot.angle, 0]}
        >
          <RoundedBox args={[0.58, 0.4, 0.1]} radius={0.05} smoothness={3}>
            <meshStandardMaterial
              ref={(m) => {
                mats.current[i] = m;
              }}
              color={palette.card}
              emissive={palette.litEmissive}
              emissiveIntensity={0}
              roughness={0.5}
              metalness={0.05}
            />
          </RoundedBox>
        </group>
      ))}
    </group>
  );
}

function Core({ palette }: { palette: Palette }) {
  return (
    <Float speed={1.3} rotationIntensity={0.5} floatIntensity={0.5}>
      <mesh>
        <icosahedronGeometry args={[0.8, 0]} />
        <meshStandardMaterial color={palette.core} roughness={0.35} metalness={0.25} />
      </mesh>
      <mesh>
        <icosahedronGeometry args={[0.92, 1]} />
        <meshBasicMaterial color={palette.wire} wireframe transparent opacity={0.45} />
      </mesh>
    </Float>
  );
}

export default function HeroScene() {
  const palette = usePalette();
  const [still] = useState(() =>
    typeof window !== "undefined" ? window.matchMedia("(prefers-reduced-motion: reduce)").matches : false,
  );

  return (
    <div className="hero-scene" aria-hidden="true">
      <Canvas camera={{ position: [0, 1.6, 10.2], fov: 40 }} dpr={[1, 2]} gl={{ alpha: true, antialias: true }}>
        <ambientLight intensity={0.9} />
        <directionalLight position={[6, 9, 7]} intensity={1.1} />
        <directionalLight position={[-7, -3, -5]} intensity={0.35} />
        <Core palette={palette} />
        <Ring still={still} palette={palette} />
      </Canvas>
    </div>
  );
}
