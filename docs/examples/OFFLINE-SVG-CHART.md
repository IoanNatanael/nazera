# Offline SVG chart (NZ889)

`document_svg_chart.build_svg(LineChart)` accepts only the existing exact typed
PDF chart inputs: at most two series, at most 512 total points, bounded rational
numbers and strictly ordered X per series. It returns `SvgResult` (UTF-8 SVG
bytes, 1400×900, SHA-256) or a fixed `Refused`. No files, network, external
resources, third-party renderer, arbitrary SVG parser or export grant are used.
Every sample remains in its vector path; geometry uses exact rational common
bounds and coordinates are serialized to six decimal places, not subsampled.
Axis labels prefer short terminating decimals, otherwise use explicitly marked
approximate decimal notation; exact rational domain endpoints remain in the
footer. Unsupported glyphs or an overfull layout are refused, never shortened.
Text uses generic local sans-serif; rendering depends on the viewer's installed
font and is not a Windows font qualification. Only fixed SVG path, line and
text primitives are emitted; literal text is XML-escaped, no active/link/image/
style/metadata content is generated. PDF/PNG generators remain unchanged.

Word-aware wrapping retains all characters and surrounding spaces, splitting
inside a token only when that token cannot fit. For a colliding X-axis label
layout, six then five significant decimal figures are preferred (higher precision is
tried if needed to distinguish a close domain). Approximate labels are marked
`~`, numerically duplicate
labels are never used. Only if five labels cannot safely fit or remain distinct
are endpoints (or a shared single label) used. Exact domain and geometry remain.
