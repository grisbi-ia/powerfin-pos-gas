/**
 * Fixed colour per fuel grade, for the product cards the dispatcher taps.
 *
 * The dispatcher asked for stable colours (Naranjal, 2026-12-02) so the grade is
 * recognisable at a glance on the touch screen:
 *
 *   Eco    → green
 *   Diésel → orange
 *   Súper  → off-white / beige
 *
 * Everything else keeps the neutral grey card. Colour is NEVER the only signal:
 * the grade name is always printed on the card, so a colour-blind dispatcher (or
 * a monochrome print) loses nothing.
 *
 * Matching is by grade code **and** name, accent/case insensitive, because each
 * station names them differently: `ECO_PAIS` (PAUTE) vs `EXTRA-ECO` (Naranjal),
 * `SUPER` vs `Súper`.
 */

export type GradeThemeKey = 'eco' | 'diesel' | 'super' | 'other';

export interface GradeTheme {
	key: GradeThemeKey;
	/** Full class string for the card (background, border, hover, text). */
	card: string;
	/** Title line (grade name). */
	title: string;
	/** Secondary line (price, hose). */
	sub: string;
	/** Small colour dot, so the card reads as a chip too. */
	dot: string;
}

const THEMES: Record<GradeThemeKey, GradeTheme> = {
	eco: {
		key: 'eco',
		card: 'bg-green-100 border-green-400 hover:border-green-600 active:bg-green-200',
		title: 'text-green-900',
		sub: 'text-green-700',
		dot: 'bg-green-500'
	},
	diesel: {
		key: 'diesel',
		card: 'bg-orange-100 border-orange-400 hover:border-orange-600 active:bg-orange-200',
		title: 'text-orange-900',
		sub: 'text-orange-700',
		dot: 'bg-orange-500'
	},
	super: {
		key: 'super',
		card: 'bg-amber-50 border-amber-300 hover:border-amber-500 active:bg-amber-100',
		title: 'text-amber-900',
		sub: 'text-amber-700',
		dot: 'bg-amber-400'
	},
	other: {
		key: 'other',
		card: 'bg-gray-50 border-gray-200 hover:border-primary',
		title: 'text-gray-800',
		sub: 'text-gray-500',
		dot: 'bg-gray-400'
	}
};

/** Upper-case, accent-free key used only to classify the grade. */
function normalize(value: string | null | undefined): string {
	return (value ?? '')
		.normalize('NFD')
		.replace(/[\u0300-\u036f]/g, '')
		.trim()
		.toUpperCase();
}

/**
 * Resolve the palette for a grade. Accepts the grade code and/or its name; the
 * first one that matches a known fuel wins, else the neutral card.
 */
export function gradeTheme(
	code?: string | null,
	name?: string | null
): GradeTheme {
	for (const value of [code, name]) {
		const key = normalize(value);
		if (!key) continue;
		// `ECO` last-match check is intentionally broad: ECO_PAIS, EXTRA-ECO, ECO.
		if (key.includes('DIESEL')) return THEMES.diesel;
		if (key.includes('ECO')) return THEMES.eco;
		if (key.includes('SUPER')) return THEMES.super;
	}
	return THEMES.other;
}
