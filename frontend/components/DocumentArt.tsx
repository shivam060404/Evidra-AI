export function DocumentArt() {
  return (
    <svg
      aria-hidden="true"
      className="documentArt"
      viewBox="0 0 560 240"
      fill="none"
    >
      <defs>
        <linearGradient id="sheet" x2="1" y2="1">
          <stop stopColor="#fff" />
          <stop offset="1" stopColor="#b9e7dc" />
        </linearGradient>
        <linearGradient id="mesh">
          <stop stopColor="#5ff4bb" stopOpacity="0" />
          <stop offset="1" stopColor="#5ff4bb" />
        </linearGradient>
        <radialGradient id="glass">
          <stop stopColor="#d3fff1" stopOpacity=".65" />
          <stop offset=".86" stopColor="#58ddae" stopOpacity=".65" />
          <stop offset="1" stopColor="#047c64" />
        </radialGradient>
      </defs>
      {Array.from({ length: 38 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${165 + i * 3} C 180 ${260 - i * 4} 235 ${-130 + i * 10} 385 ${70 + i * 4} S 555 ${160 - i * 7} 620 ${80 - i * 4}`}
          stroke="url(#mesh)"
          opacity=".45"
          strokeWidth=".8"
        />
      ))}
      <g transform="translate(265 31) rotate(-12 73 90)">
        <rect
          width="143"
          height="177"
          rx="11"
          transform="rotate(27 69 117)"
          fill="#3fae91"
          stroke="#97ffda"
        />
        <rect
          width="143"
          height="177"
          rx="11"
          transform="rotate(13 69 117)"
          fill="#85d7c2"
          stroke="#d4fff1"
        />
        <rect
          width="143"
          height="177"
          rx="11"
          fill="url(#sheet)"
          stroke="white"
        />
        <path stroke="#126556" strokeWidth="6" d="M18 23h52" />
        <path
          stroke="#86bfb0"
          strokeWidth="4"
          d="M18 39h104M18 49h71M18 125h106M18 136h89M18 148h102"
        />
        {[18, 31, 23, 44, 37, 51].map((h, i) => (
          <rect
            key={i}
            x={19 + i * 17}
            y={109 - h}
            width="10"
            height={h}
            rx="2"
            fill={i % 2 ? "#17ac82" : "#086452"}
          />
        ))}
      </g>
      <path
        stroke="#062e2a"
        strokeWidth="22"
        strokeLinecap="round"
        d="M426 154l47 48"
      />
      <path
        stroke="#53dcb1"
        strokeWidth="14"
        strokeLinecap="round"
        d="M426 151l47 48"
      />
      <circle
        cx="396"
        cy="120"
        r="51"
        fill="url(#glass)"
        stroke="#063e35"
        strokeWidth="10"
      />
      <circle cx="396" cy="120" r="53" stroke="#98fcdc" strokeWidth="5" />
      <path
        d="M375 122l14 14 28-32"
        stroke="#064b42"
        strokeWidth="8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
