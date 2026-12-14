import { describe, it, expect } from 'vitest';
import {
	formatTicketDate,
	formatTicketDateTime,
	formatTicketTime
} from './ticket-datetime';

describe('ticket date/time (always Ecuador, UTC-5)', () => {
	it('formats an instant with -05:00 offset', () => {
		expect(formatTicketDate('2026-12-13T23:52:59.282049-05:00')).toBe('13/12/2026');
		expect(formatTicketTime('2026-12-13T23:52:59.282049-05:00')).toBe('23:52:59');
		expect(formatTicketDateTime('2026-12-13T21:56:03.605054-05:00')).toBe(
			'13/12/2026 21:56:03'
		);
	});

	it('formats a UTC instant in Ecuador time, even across midnight', () => {
		// 2026-12-14 04:30 UTC is still 2026-12-13 23:30 in Ecuador: a shift that
		// closed "at 23:30" must not print as the next day.
		expect(formatTicketDate('2026-12-14T04:30:00Z')).toBe('13/12/2026');
		expect(formatTicketTime('2026-12-14T04:30:00Z')).toBe('23:30:00');
	});

	it('uses 24h clock and zero-pads (no "p. m." or "9:5")', () => {
		expect(formatTicketTime('2026-12-13T09:05:07-05:00')).toBe('09:05:07');
		expect(formatTicketTime('2026-12-13T00:00:00-05:00')).toBe('00:00:00');
	});

	it('returns an empty string for missing or invalid values', () => {
		expect(formatTicketDate(null)).toBe('');
		expect(formatTicketDate(undefined)).toBe('');
		expect(formatTicketDate('')).toBe('');
		expect(formatTicketDate('not-a-date')).toBe('');
		expect(formatTicketTime(null)).toBe('');
		expect(formatTicketDateTime(null)).toBe('');
		expect(formatTicketDateTime('nope')).toBe('');
	});
});
