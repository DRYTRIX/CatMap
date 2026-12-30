/**
 * The CatMap mark: a map pin with cat ears ("Porch Light" brand). The same
 * shape is the favicon/app icon (public/favicon.svg) and the map marker
 * (lib/markers.js). Decorative by default; pass `title` to name it.
 */
export default function BrandMark({ size = 32, title, className = "brand-mark" }) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role={title ? "img" : undefined}
      aria-label={title || undefined}
      aria-hidden={title ? undefined : "true"}
      focusable="false"
    >
      <path d="M14 20 L15 3 L28 11 Z M50 20 L49 3 L36 11 Z" fill="var(--brand-mark, #e0a021)" />
      <path
        d="M32 61 C32 61 9 39 9 27 C9 14 19 7 32 7 C45 7 55 14 55 27 C55 39 32 61 32 61 Z"
        fill="var(--brand-mark, #e0a021)"
      />
      <ellipse cx="24.5" cy="27" rx="3.2" ry="4.4" fill="#1b2440" />
      <ellipse cx="39.5" cy="27" rx="3.2" ry="4.4" fill="#1b2440" />
    </svg>
  );
}
