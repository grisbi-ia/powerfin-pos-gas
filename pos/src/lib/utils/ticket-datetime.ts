/**
 * Date/time formatting for printed tickets (shift close, reprints).
 *
 * Why not `toLocaleString('es-EC')` directly: that uses the device timezone.
 * A tablet set to UTC (or to another country) printed the closing hour 5 hours
 * ahead, and the ticket is the fiscal-adjacent record of WHEN the shift closed
 * — it must be Ecuador time (UTC-5) no matter how the tablet is configured.
 * The backend already works in `ECUADOR_TZ` (app/config.py), so the ticket
 * matches it.
 *
 * Format is fixed and hand-assembled (dd/MM/yyyy, HH:mm:ss) instead of relying
 * on locale output, which varies between browsers ("13/12/2026" vs
 * "12/13/2026", 12h vs 24h with "p. m.").
 */

export const TICKET_TIME_ZONE = 'America/Guayaquil';

function partsOf(value: string | Date | null | undefined): Record<string, string> | null {
	if (value == null || value === '') return null;
	const date = value instanceof Date ? value : new Date(value);
	if (Number.isNaN(date.getTime())) return null;

	const fmt = new Intl.DateTimeFormat('en-GB', {
		timeZone: TICKET_TIME_ZONE,
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		hour: '2-digit',
		minute: '2-digit',
		second: '2-digit',
		hour12: false
	});

	const out: Record<string, string> = {};
	for (const p of fmt.formatToParts(date)) {
		if (p.type !== 'literal') out[p.type] = p.value;
	}
	// Some engines render midnight as "24" with hour12: false.
	if (out.hour === '24') out.hour = '00';
	return out;
}

/** dd/MM/yyyy in Ecuador time, or '' when the value is missing/invalid. */
export function formatTicketDate(value: string | Date | null | undefined): string {
	const p = partsOf(value);
	return p ? `${p.day}/${p.month}/${p.year}` : '';
}

/** HH:mm:ss (24h) in Ecuador time, or '' when the value is missing/invalid. */
export function formatTicketTime(value: string | Date | null | undefined): string {
	const p = partsOf(value);
	return p ? `${p.hour}:${p.minute}:${p.second}` : '';
}

/** dd/MM/yyyy HH:mm:ss in Ecuador time, or '' when the value is missing/invalid. */
export function formatTicketDateTime(value: string | Date | null | undefined): string {
	const p = partsOf(value);
	return p ? `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}:${p.second}` : '';
}
