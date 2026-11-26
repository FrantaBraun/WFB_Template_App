/**
 * Part of the With FBraun project template.
 * Author: František Braun <frantisek.braun95@gmail.com>
 * Freely available as a template for building custom applications.
 */

// The pictures of the Services page: one small drawn scene per service, in the
// same violet as the icons. They are inline SVG (no image files to load or to
// get out of date), drawn on a 240x160 canvas with strokes in currentColor and
// fills as Tailwind classes, so light and dark mode need no second drawing.
// Like the icons they are matched to the texts by POSITION (the i-th picture
// belongs to the i-th item of `services.items`); an item without one is shown
// without a picture. Purely decorative: the text next to them says it all.
import type { ReactNode } from 'react'

const surface = 'fill-white dark:fill-slate-900'
const tint = 'fill-violet-200 dark:fill-violet-800'
const mid = 'fill-violet-400 dark:fill-violet-500'
const accent = 'fill-violet-700 dark:fill-violet-300'
const badge = 'fill-violet-700 stroke-white dark:fill-violet-300 dark:stroke-slate-900'
const onAccent = 'stroke-white dark:stroke-slate-900'

/** Strokes and fills the scenes below share: outlines in currentColor, flat shapes without an outline. */
function Scene({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 240 160"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="h-full w-full"
    >
      {children}
    </svg>
  )
}

/** A website: a browser window with a headline, a picture and a button, and the pencil of its administration. */
function WebScene() {
  return (
    <Scene>
      <rect x="28" y="20" width="184" height="116" rx="10" className={surface} />
      <path d="M28 42h184" />
      <circle cx="42" cy="31" r="3" className={accent} stroke="none" />
      <circle cx="53" cy="31" r="3" className={mid} stroke="none" />
      <circle cx="64" cy="31" r="3" className={tint} stroke="none" />
      <rect x="80" y="26" width="108" height="10" rx="5" className={tint} stroke="none" />
      <rect x="42" y="56" width="88" height="12" rx="4" className={accent} stroke="none" />
      <rect x="42" y="76" width="72" height="6" rx="3" className={tint} stroke="none" />
      <rect x="42" y="88" width="58" height="6" rx="3" className={tint} stroke="none" />
      <rect x="42" y="104" width="36" height="14" rx="7" className={accent} stroke="none" />
      <rect x="146" y="56" width="52" height="62" rx="6" className={tint} stroke="none" />
      <circle cx="162" cy="71" r="5" className={surface} stroke="none" />
      <path d="M148 116 164 92l12 14 8-8 12 18Z" className={mid} stroke="none" />
      <circle cx="204" cy="130" r="17" strokeWidth={3} className={badge} />
      <g transform="translate(194.4 120.4) scale(0.8)" className={onAccent}>
        <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z" />
        <path d="m15 5 4 4" />
      </g>
    </Scene>
  )
}

/** An integration: two applications passing data to each other through a connector. */
function IntegrationScene() {
  return (
    <Scene>
      <rect x="20" y="40" width="64" height="80" rx="8" className={surface} />
      <rect x="30" y="50" width="30" height="8" rx="4" className={accent} stroke="none" />
      <rect x="30" y="68" width="44" height="6" rx="3" className={tint} stroke="none" />
      <rect x="30" y="80" width="44" height="6" rx="3" className={tint} stroke="none" />
      <rect x="30" y="92" width="44" height="6" rx="3" className={tint} stroke="none" />
      <rect x="30" y="104" width="28" height="6" rx="3" className={tint} stroke="none" />

      <rect x="156" y="40" width="64" height="80" rx="8" className={surface} />
      <rect x="166" y="50" width="30" height="8" rx="4" className={accent} stroke="none" />
      <rect x="166" y="68" width="44" height="6" rx="3" className={tint} stroke="none" />
      <rect x="166" y="80" width="44" height="6" rx="3" className={tint} stroke="none" />
      <rect x="166" y="92" width="44" height="6" rx="3" className={tint} stroke="none" />
      <rect x="166" y="104" width="28" height="6" rx="3" className={tint} stroke="none" />

      <path d="M92 64h56m-8-7 8 7-8 7" />
      <path d="M148 96H92m8-7-8 7 8 7" />
      <circle cx="108" cy="64" r="3.5" className={accent} stroke="none" />
      <circle cx="132" cy="96" r="3.5" className={accent} stroke="none" />

      <circle cx="120" cy="80" r="11" strokeWidth={3} className={badge} />
      <g transform="translate(112.8 72.8) scale(0.6)" className={onAccent} strokeWidth={2.6}>
        <path d="M12 22v-5" />
        <path d="M9 8V2" />
        <path d="M15 8V2" />
        <path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z" />
      </g>
    </Scene>
  )
}

/** Automation: data goes in, a process runs by itself on a schedule, the result comes out. */
function AutomationScene() {
  return (
    <Scene>
      <rect x="20" y="58" width="52" height="44" rx="8" className={surface} />
      <rect x="30" y="68" width="32" height="5" rx="2.5" className={tint} stroke="none" />
      <rect x="30" y="79" width="24" height="5" rx="2.5" className={tint} stroke="none" />
      <rect x="30" y="90" width="30" height="5" rx="2.5" className={tint} stroke="none" />

      <path d="M76 80h18m-7-6 7 6-7 6" />
      <circle cx="120" cy="80" r="22" strokeWidth={3} className={badge} />
      <g transform="translate(108 68)" className={onAccent}>
        <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
        <path d="M21 3v5h-5" />
        <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
        <path d="M8 16H3v5" />
      </g>
      <path d="M146 80h18m-7-6 7 6-7 6" />

      <rect x="168" y="58" width="52" height="44" rx="8" className={surface} />
      <circle cx="194" cy="80" r="13" className={tint} stroke="none" />
      <path d="m187.5 80.5 4.5 4.5 8.5-9.5" strokeWidth={3} />

      <path d="M34 128h172" className="opacity-40" />
      <circle cx="44" cy="128" r="5" className={surface} />
      <circle cx="92" cy="128" r="5" className={surface} />
      <circle cx="140" cy="128" r="5" className={accent} />
      <circle cx="188" cy="128" r="5" className={surface} />
    </Scene>
  )
}

/** Digitization: a sheet of paper turned into a table on a screen. */
function DigitizationScene() {
  return (
    <Scene>
      <g transform="rotate(-7 56 78)">
        <rect x="28" y="38" width="56" height="76" rx="4" className={surface} />
        <rect x="38" y="52" width="36" height="5" rx="2.5" className={tint} stroke="none" />
        <rect x="38" y="64" width="36" height="5" rx="2.5" className={tint} stroke="none" />
        <rect x="38" y="76" width="24" height="5" rx="2.5" className={tint} stroke="none" />
        <rect x="38" y="88" width="30" height="5" rx="2.5" className={tint} stroke="none" />
      </g>

      <path d="M98 78h28m-8-7 8 7-8 7" />

      <rect x="136" y="38" width="84" height="62" rx="6" className={surface} />
      <path d="M178 100v14M164 114h28" />
      <rect x="144" y="46" width="68" height="9" rx="3" className={accent} stroke="none" />
      <rect x="144" y="60" width="68" height="6" rx="3" className={tint} stroke="none" />
      <rect x="144" y="70" width="68" height="6" rx="3" className={tint} stroke="none" />
      <rect x="144" y="80" width="42" height="6" rx="3" className={tint} stroke="none" />

      <circle cx="220" cy="38" r="12" strokeWidth={3} className={badge} />
      <path d="m214.5 38.5 3.5 3.5 6.5-7.5" className={onAccent} strokeWidth={2.6} />
    </Scene>
  )
}

/** Websites, integrations, automation, digitization - the order of `services.items`. */
const serviceScenes = [WebScene, IntegrationScene, AutomationScene, DigitizationScene]

/** The picture of the `index`-th service in a tinted panel, or nothing when that service has none. */
export function ServiceIllustration({ index, className = '' }: { index: number; className?: string }) {
  const SceneComponent = serviceScenes[index]
  if (!SceneComponent) return null
  return (
    <div
      aria-hidden="true"
      className={`rounded-xl bg-violet-50 p-3 text-violet-700 dark:bg-violet-950/50 dark:text-violet-300 ${className}`}
    >
      <SceneComponent />
    </div>
  )
}
