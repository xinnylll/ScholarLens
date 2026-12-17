export function Lens() {
  return (
    <svg viewBox="0 0 40 40" aria-hidden="true" className="lens">
      <g fill="none" strokeWidth="2.5">
        <ellipse cx="19" cy="20" rx="17" ry="9" transform="rotate(-43 19 20)" stroke="#048779" />
        <ellipse cx="19" cy="20" rx="17" ry="9" transform="rotate(43 19 20)" stroke="#173956" />
      </g>
      <circle cx="19" cy="20" r="4" fill="#0fa899" />
      <circle cx="32" cy="9" r="4" fill="#0fa899" stroke="white" strokeWidth="1.5" />
    </svg>
  )
}
