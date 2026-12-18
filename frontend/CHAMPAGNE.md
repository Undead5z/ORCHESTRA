# Champagne Intelligence

The eight React routes share a graphite and ivory theme. The theme switch stores the existing theme preference locally. Dark is the default. Color tokens, motion, layout breakpoints and control styles live in src/index.css. Fontsource supplies Inter and Space Grotesk locally through Vite.

## Visual language

The Harvee reference informed the editorial scale, high contrast, pill actions and workflow. The first film informed the warm light field, staged headline, technical illustration, depth and oversized closing composer. The second informed the plum field, ivory input and chronological activity cards. The boards guided navigation, compact metrics, report hierarchy and the agent directory. Studio.tsx draws original SVG sculptures with gradients and reusable geometry. The landing demonstration is illustrative. The team showcase switches independently between six sculptures. The sales illustration uses the previously checked demo CSV and stays separate from current mission data.

## Behavior

- App.tsx keeps navigation outside the animated route content. The desktop rail collapses and the mobile menu supports Escape. Mission History requests timestamps for a finished row to display duration separately from the Open action.
- Mission.tsx keeps the existing upload and polling logic. New activity is keyed by sequence. The stream follows messages until scrolled up. The workflow uses actual agent starts and task dependencies. A completed call does not establish independent agent availability.
- Results show checked findings independently of overall mission status. Group bars show absolute magnitudes with signed numeric labels for supported single-measure groups. Preview and download use original artifact bytes.
- Standard CSS transitions handle controls and page entry. IntersectionObserver gates decorative rotation. Browsers with scroll timelines add depth. Reduced motion disables transitions and animations.

## Verification

Run npm run lint and npm run build in frontend. Run the existing backend tests through its virtual environment. For visual checks use an isolated provider replay and a previously completed mission response. Check both themes at 390, 768, 1024, 1440 and 1920 CSS pixels. Exercise invalid and valid uploads, chart selection, cancellation, partial status, checked findings, preview dialogs, downloads, search, connectivity loss, theme persistence and reduced motion. Keep screenshots and runtime files outside Git.
