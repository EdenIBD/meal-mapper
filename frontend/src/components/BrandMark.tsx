export function BrandMark() {
  return (
    <div className="brand-mark" aria-label="Meal Mapper">
      <svg viewBox="0 0 40 40" aria-hidden="true">
        <path d="M8 9 20 5l12 8-4 15-14 6L5 22Z" />
        <path d="m8 9 6 25M20 5l8 23M5 22l27-9M14 34l18-21" />
        <circle cx="8" cy="9" r="3" />
        <circle cx="20" cy="5" r="3" />
        <circle cx="32" cy="13" r="3" />
        <circle cx="28" cy="28" r="3" />
        <circle cx="14" cy="34" r="3" />
        <circle cx="5" cy="22" r="3" />
      </svg>
      <span>Meal Mapper</span>
    </div>
  );
}
