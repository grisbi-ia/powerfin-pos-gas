import { describe, it, expect } from 'vitest';
import { gradeTheme } from './grade-theme';

describe('gradeTheme', () => {
	it('paints Eco green (both station namings)', () => {
		expect(gradeTheme('ECO_PAIS', 'Eco País').key).toBe('eco');
		expect(gradeTheme('EXTRA-ECO', 'Extra Eco').key).toBe('eco');
		expect(gradeTheme('ECO', 'eco').key).toBe('eco');
		expect(gradeTheme(null, 'Extra Eco').card).toContain('green');
	});

	it('paints Diesel orange', () => {
		expect(gradeTheme('DIESEL', 'Diésel').key).toBe('diesel');
		expect(gradeTheme('diesel', 'diesel').card).toContain('orange');
		// Accent-insensitive: "DÍESEL" must still match
		expect(gradeTheme(null, 'DÍESEL').key).toBe('diesel');
	});

	it('paints Súper beige / off-white', () => {
		expect(gradeTheme('SUPER', 'Súper').key).toBe('super');
		expect(gradeTheme('SUPER', 'Súper').card).toContain('amber');
	});

	it('falls back to the neutral card for anything else', () => {
		expect(gradeTheme('ACEITE', 'Aceite 20W50').key).toBe('other');
		expect(gradeTheme(null, null).key).toBe('other');
		expect(gradeTheme('', '').key).toBe('other');
	});

	it('always returns every class needed by the card', () => {
		for (const code of ['ECO_PAIS', 'DIESEL', 'SUPER', 'ACEITE']) {
			const theme = gradeTheme(code, code);
			expect(theme.card).toContain('border');
			expect(theme.title).toContain('text-');
			expect(theme.sub).toContain('text-');
			expect(theme.dot).toContain('bg-');
		}
	});
});
