import { teamHue } from "./format";

export interface TeamColors {
  /** Main jersey colour: badges, win bar, chart lines. */
  primary: string;
  /** Accent colour: second stop of the badge gradient. */
  secondary: string;
}

// Design tokens (ADR 0007): IPL jersey colours by team name, old names included.
const IPL: Record<string, TeamColors> = {
  "chennai super kings": { primary: "#F9CD05", secondary: "#0081E9" },
  "mumbai indians": { primary: "#004BA0", secondary: "#D1AB3E" },
  "royal challengers bengaluru": { primary: "#EC1C24", secondary: "#2B2A29" },
  "royal challengers bangalore": { primary: "#EC1C24", secondary: "#2B2A29" },
  "kolkata knight riders": { primary: "#3A225D", secondary: "#D4AF37" },
  "sunrisers hyderabad": { primary: "#FF822A", secondary: "#1A1A1A" },
  "rajasthan royals": { primary: "#EA1A85", secondary: "#254AA5" },
  "delhi capitals": { primary: "#17479E", secondary: "#EF1B23" },
  "delhi daredevils": { primary: "#17479E", secondary: "#EF1B23" },
  "punjab kings": { primary: "#DD1F2D", secondary: "#A7A9AC" },
  "kings xi punjab": { primary: "#DD1F2D", secondary: "#A7A9AC" },
  "gujarat titans": { primary: "#1B2133", secondary: "#DBBE6E" },
  "lucknow super giants": { primary: "#0057B8", secondary: "#F28B00" },
};

/** Jersey colours for a known team, else a stable colour pair derived from its id. */
export function teamColors(team: { id: string; name: string }): TeamColors {
  const known = IPL[team.name.trim().toLowerCase()];
  if (known) return known;
  const hue = teamHue(team.id);
  return { primary: `hsl(${hue} 70% 46%)`, secondary: `hsl(${(hue + 40) % 360} 75% 38%)` };
}

export function teamGradient(team: { id: string; name: string }): string {
  const { primary, secondary } = teamColors(team);
  return `linear-gradient(135deg, ${primary} 0%, ${primary} 45%, ${secondary} 100%)`;
}
