import type { ReactNode, SVGProps } from "react";

/**
 * Approved EdVidura icon set: 24px grid, 1.75 stroke, round caps and joins, `currentColor`.
 * Used for primary navigation and key actions. Long-tail icons elsewhere stay on lucide-react
 * (same 1.75 stroke convention) so a screen never mixes stroke weights.
 */
export type BrandIconProps = Omit<SVGProps<SVGSVGElement>, "children"> & { size?: number };

function make(paths: ReactNode, strokeWidth = 1.75) {
  return function BrandIcon({ size = 20, ...rest }: BrandIconProps) {
    return (
      <svg
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        focusable="false"
        {...rest}
      >
        {paths}
      </svg>
    );
  };
}

export const IconHome = make(<path d="M3.5 11 12 4l8.5 7M5.5 9.5V20h13V9.5M9.5 20v-5.5h5V20" />);
export const IconBook = make(
  <path d="M12 6.5C10.3 5 8 4.5 4.5 4.5v13c3.5 0 5.8.5 7.5 2 1.7-1.5 4-2 7.5-2v-13C16 4.5 13.7 5 12 6.5ZM12 6.5v13" />,
);
export const IconQuiz = make(
  <>
    <rect x="4.5" y="3.5" width="15" height="17" rx="3" />
    <path d="m8.3 9 1.5 1.5L12.3 8M8.3 15l1.5 1.5 2.5-2.5M14.5 9.5h2.2M14.5 15.5h2.2" />
  </>,
);
export const IconChart = make(<path d="M4.5 20V4.5M4.5 20h15M8.5 16v-4M12.5 16V8M16.5 16v-6.5" />);
export const IconUsers = make(
  <>
    <circle cx="9" cy="8.5" r="3.5" />
    <path d="M2.8 19.5c.4-3.3 3-5 6.2-5s5.8 1.7 6.2 5M16 5.4a3.4 3.4 0 0 1 0 6.2M18.2 14.8c1.6.7 2.7 2.2 3 4.7" />
  </>,
);
export const IconCube = make(
  <path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Zm0 9 8-4.5M12 12 4 7.5M12 12v9" />,
);
export const IconSpark = make(
  <path d="M12 3.5 13.8 9l5.7 1.8-5.7 1.8L12 18.2l-1.8-5.6-5.7-1.8L10.2 9 12 3.5ZM19 16.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8Z" />,
  1.6,
);
export const IconBlocks = make(
  <>
    <rect x="3.5" y="12.5" width="8" height="8" rx="2" />
    <rect x="12.5" y="12.5" width="8" height="8" rx="2" />
    <rect x="8" y="3.5" width="8" height="8" rx="2" />
  </>,
);
export const IconCog = make(
  <>
    <circle cx="12" cy="12" r="3" />
    <path d="M12 3.5v2.2M12 18.3v2.2M20.5 12h-2.2M5.7 12H3.5M18 6l-1.6 1.6M7.6 16.4 6 18M18 18l-1.6-1.6M7.6 7.6 6 6" />
  </>,
);
export const IconBell = make(
  <path d="M6 16.5V11a6 6 0 1 1 12 0v5.5l1.5 1.5h-15L6 16.5ZM10 20.5h4" />,
);
export const IconSearch = make(
  <>
    <circle cx="10.5" cy="10.5" r="6" />
    <path d="m15 15 5 5" />
  </>,
);
export const IconPlus = make(<path d="M12 5v14M5 12h14" />, 2);
export const IconCheck = make(<path d="m5 12.5 4.5 4.5L19 7.5" />, 2);
export const IconArrow = make(<path d="M5 12h14M13 6l6 6-6 6" />, 1.9);
export const IconCap = make(
  <path d="m12 4.5 9.5 4.7L12 14 2.5 9.2 12 4.5ZM6.5 11.6v4.2c1.4 1.6 3.4 2.5 5.5 2.5s4.1-.9 5.5-2.5v-4.2M21.5 9.2v5.3" />,
);
export const IconLink = make(
  <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1" />,
);
export const IconShield = make(
  <path d="M12 3.5 19 6v5.5c0 4.2-2.8 7.6-7 9-4.2-1.4-7-4.8-7-9V6l7-2.5ZM8.8 12l2.3 2.3L15.5 10" />,
);
export const IconChevron = make(<path d="m8 10 4 4 4-4" />, 1.9);
