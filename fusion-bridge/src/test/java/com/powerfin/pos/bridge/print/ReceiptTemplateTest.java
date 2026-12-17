package com.powerfin.pos.bridge.print;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ReceiptTemplateTest {

    private TemplateRenderer renderer;

    @BeforeEach
    void setUp() {
        renderer = new TemplateRenderer("/tmp/test-receipt-template-" + System.currentTimeMillis() + ".txt");
        renderer.init();
    }

    @Test
    void defaultTemplateIsNotEmpty() {
        String tpl = renderer.getTemplate();
        assertNotNull(tpl);
        assertFalse(tpl.isBlank());
        assertTrue(tpl.contains("TOTAL"), "Default template should contain TOTAL");
        assertTrue(tpl.contains("GRACIAS"), "Default template should contain GRACIAS");
    }

    @Test
    void render_producesNonEmptyBytes() {
        byte[] receipt = renderer.render(minimalData());

        assertNotNull(receipt);
        assertTrue(receipt.length > 0);
    }

    @Test
    void render_substitutesPlaceholder() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.locationName = "GASOLINERA TEST";

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("GASOLINERA TEST"));
    }

    @Test
    void render_includesCutCommand() {
        byte[] receipt = renderer.render(minimalData());

        boolean hasCut = containsSequence(receipt, new byte[] { 0x1D, 0x56 });
        assertTrue(hasCut, "Receipt must contain GS V (cut) command");
    }

    @Test
    void render_neverSendsBoldCommands() {
        byte[] receipt = renderer.render(minimalData());
        String text = printedText(receipt);

        assertFalse(containsSequence(receipt, new byte[] { 0x1B, 'E', 1 }),
                "Tickets must print in normal weight: no ESC E 1");
        assertFalse(containsSequence(receipt, new byte[] { 0x1B, '!' }),
                "Tickets must not use ESC ! (bit 3 is bold)");
        assertTrue(text.contains("TOTAL:  $10.00"), text);
        assertFalse(text.contains("[BOLD]"), "Template tags must never be printed");
    }

    @Test
    void cashMovementAndShiftCloseNeverSendBoldCommands() {
        ReceiptBuilder.CashMovementData cash = new ReceiptBuilder.CashMovementData();
        cash.locationName = "TEST";
        cash.movementType = "INGRESO";
        cash.amount = "10.00";
        cash.date = "02/12/2026";
        cash.time = "10:00";

        byte[] cashReceipt = renderer.renderCashMovement(cash);
        assertFalse(containsSequence(cashReceipt, new byte[] { 0x1B, 'E', 1 }),
                "Cash movement ticket must not turn bold on");
        assertFalse(containsSequence(cashReceipt, new byte[] { 0x1B, '!' }));
        assertTrue(printedText(cashReceipt).contains("TOTAL:  $10.00"));

        ReceiptBuilder.ShiftCloseData close = new ReceiptBuilder.ShiftCloseData();
        close.locationName = "TEST";
        close.shiftId = "1";
        close.userName = "cajero";
        close.closedAt = "02/12/2026 16:00";
        close.totalSales = "25.00";

        byte[] closeReceipt = renderer.renderShiftClose(close);
        assertFalse(containsSequence(closeReceipt, new byte[] { 0x1B, 'E', 1 }),
                "Shift close ticket must not turn bold on");
        assertFalse(containsSequence(closeReceipt, new byte[] { 0x1B, '!' }));
        assertTrue(printedText(closeReceipt).contains("CIERRE DE TURNO"));
        assertTrue(printedText(closeReceipt).contains("TOTAL VENTAS DEL TURNO: $ 25.00"));
    }

    @Test
    void render_stripsBoldTagsFromLegacyTemplateWithoutStyling() {
        // Templates saved on disk (or edited via API) may still carry [BOLD].
        // The tags must be stripped, never printed, and must not turn bold on.
        String legacy = "[CENTER][BOLD]MI GASOLINERA[/BOLD][/CENTER]\n" +
                "[BOLD]TOTAL: $ {{amount}}[/BOLD]\n[CUT]";
        try {
            renderer.saveTemplate(legacy);
        } catch (IOException e) {
            fail(e);
        }

        byte[] receipt = renderer.render(minimalData());
        String text = printedText(receipt);

        assertTrue(text.contains("MI GASOLINERA"), text);
        assertTrue(text.contains("TOTAL: $ 10.00"), text);
        assertFalse(text.contains("[BOLD]"), "[BOLD] must never reach the paper");
        assertFalse(text.contains("[/BOLD]"), "[/BOLD] must never reach the paper");
        assertFalse(containsSequence(receipt, new byte[] { 0x1B, 'E', 1 }));
        assertFalse(containsSequence(receipt, new byte[] { 0x1B, '!' }));
    }

    @Test
    void render_includesCenterAlign() {
        byte[] receipt = renderer.render(minimalData());

        // Center align: ESC a 0x01
        boolean hasCenter = containsSequence(receipt, new byte[] { 0x1B, 'a', 0x01 });
        assertTrue(hasCenter, "Receipt must contain center align for header");
    }

    @Test
    void render_conditionalCustomerBlock_visibleWhenCustomerPresent() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.customerName = "Juan Pérez";

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("Juan Pérez"),
                "Customer block should be visible when customerName is set");
    }

    @Test
    void render_conditionalCustomerBlock_hiddenWhenCustomerAbsent() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.customerName = null;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertFalse(text.contains("Cliente:"),
                "Customer block should be hidden when no customerName");
    }

    @Test
    void render_showsDispatchNumber_whenOrderIdPresent() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.orderId = "OV-20261202161013-236";

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("DESPACHO: OV-20261202161013-236"),
                "The dispatch number must be printed so a ticket can be traced");
    }

    @Test
    void render_hidesDispatchNumber_whenOrderIdAbsent() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.orderId = null;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertFalse(text.contains("DESPACHO:"),
                "Without an order id the line must disappear (no empty label)");
        // The next conditional must still render normally
        assertFalse(text.contains("{/order}"), "Conditional tags must never be printed");
        assertFalse(text.contains("{#invoice}"), "Conditional tags must never be printed");
    }

    @Test
    void render_orderBlockDoesNotBreakTheInvoiceBlock() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.orderId = "OV-20261202161013-236";
        data.invoiceId = "001-001-000000123";

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("DESPACHO: OV-20261202161013-236"));
        assertTrue(text.contains("001-001-000000123"));
        assertFalse(text.contains("{/invoice}"), "Closing tag must not leak to paper");
    }

    @Test
    void render_conditionalInvoiceBlock_visibleWhenInvoicePresent() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.invoiceId = "001-001-000001234";

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("001-001-000001234"),
                "Invoice block should be visible when invoiceId is set");
    }

    @Test
    void render_conditionalInvoiceBlock_hiddenWhenInvoiceAbsent() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.invoiceId = null;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertFalse(text.contains("Factura:"),
                "Invoice block should be hidden when no invoiceId");
    }

    @Test
    void render_restoresThePrinterDefaultLineSpacing() {
        // ESC 2 = default line spacing of the printer. ESC 3 n was measured on a
        // 3nStar RPT004: values 0/24/30 all printed identical overlapping blocks
        // (the firmware ignores it), while ESC 2 gave readable spacing.
        byte[] receipt = renderer.render(minimalData());

        assertTrue(containsSequence(receipt, new byte[] { 0x1B, '2' }),
                "Line spacing must be restored with ESC 2 (printer default)");
        assertFalse(containsSequence(receipt, new byte[] { 0x1B, '3' }),
                "ESC 3 n is ignored by the 3nStar firmware: do not send it");
    }

    @Test
    void cashMovementAndShiftCloseUseTheSameLineSpacing() {
        ReceiptBuilder.CashMovementData cash = new ReceiptBuilder.CashMovementData();
        cash.locationName = "TEST";
        cash.movementType = "INGRESO";
        cash.amount = "10.00";
        cash.date = "02/12/2026";
        cash.time = "10:00";

        byte[] cashReceipt = renderer.renderCashMovement(cash);
        assertTrue(containsSequence(cashReceipt, new byte[] { 0x1B, '2' }),
                "Cash movement receipt must use the same line spacing");
        assertFalse(containsSequence(cashReceipt, new byte[] { 0x1B, '3' }));

        ReceiptBuilder.ShiftCloseData close = new ReceiptBuilder.ShiftCloseData();
        close.locationName = "TEST";
        close.shiftId = "1";
        close.userName = "cajero";
        close.closedAt = "02/12/2026 16:00";

        byte[] closeReceipt = renderer.renderShiftClose(close);
        assertTrue(containsSequence(closeReceipt, new byte[] { 0x1B, '2' }),
                "Shift close receipt must use the same line spacing");
        assertFalse(containsSequence(closeReceipt, new byte[] { 0x1B, '3' }));
    }

    @Test
    void render_creditBlockFeedsSpaceForTheSignature() {
        // ESC d n = print and feed n lines: real blank paper for a signature,
        // without the filler dot lines that used to fake vertical space.
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.contractCode = "IC-CNT-2026- 006/RG6";

        byte[] receipt = renderer.render(data);

        assertTrue(containsSequence(receipt, new byte[] { 0x1B, 'd', 3 }),
                "The signature block must feed 3 blank lines before FIRMA");
    }

    @Test
    void shiftCloseTicket_printsCashierAndBothMoments() {
        // Exact payload shape the POS sends (shiftData, camelCase). Regression:
        // USUARIO and APERTURA printed blank and the header time was the print
        // moment, not the closing moment.
        java.util.Map<String, Object> shiftData = new java.util.LinkedHashMap<>();
        shiftData.put("locationName", "NEOGUAYAS NARANJAL");
        shiftData.put("date", "13/12/2026");
        shiftData.put("time", "23:52:59");
        shiftData.put("userName", "Omar Pástor López");
        shiftData.put("shiftId", "44");
        shiftData.put("openedAt", "13/12/2026 21:56:03");
        shiftData.put("closedAt", "13/12/2026 23:52:59");
        shiftData.put("surplus", "");
        shiftData.put("shortage", "");
        shiftData.put("totalCash", "293.99");
        java.util.Map<String, Object> request = java.util.Map.of("shiftData", shiftData);

        ReceiptBuilder.ShiftCloseData data = ReceiptBuilder.ShiftCloseData.fromMap(request);
        String text = printedText(renderer.renderShiftClose(data));

        assertTrue(text.contains("FECHA: 13/12/2026  HORA: 23:52:59"), text);
        assertTrue(text.contains("USUARIO: Omar Pástor López"), text);
        assertTrue(text.contains("TURNO: #44"), text);
        assertTrue(text.contains("APERTURA: 13/12/2026 21:56:03"), text);
        assertTrue(text.contains("CIERRE: 13/12/2026 23:52:59"), text);
        assertFalse(text.contains("SOBRANTE"), "no surplus line when there is none");
        assertFalse(text.contains("FALTANTE"), "no shortage line when there is none");
    }

    @Test
    void render_noFeedTagWhenThereIsNoCreditBlock() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.contractCode = null;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertFalse(text.contains("[FEED"), "Template tags must never be printed");
        assertFalse(containsSequence(receipt, new byte[] { 0x1B, 'd', 3 }),
                "A cash sale must not add signature space");
    }

    @Test
    void render_separatorsAreNotPrecededByABlankLine() {
        // The renderer used to emit an extra LF before every dashed separator.
        // With ESC 2 (default pitch) that doubled the gap above the dashes.
        ReceiptBuilder.FuelReceiptData data = minimalData();

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertFalse(text.contains("\n\n"),
                "No blank line anywhere: the template's blank lines are skipped and separators must not add one");
    }

    @Test
    void render_creditSignatureBlockHasNoFillerDots() {
        // The dots existed to fake vertical space when the line pitch was 0.
        // With the printer's default spacing they are just noise on paper.
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.contractCode = "IC-CNT-2026- 006/RG6";

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        int firma = text.indexOf("FIRMA:");
        int recibido = text.indexOf("RECIBIDO POR:");
        int cedula = text.indexOf("CEDULA:");
        int contrato = text.indexOf("CONTRATO:");

        assertTrue(firma > 0, "The credit block must still print the signature lines");
        assertTrue(recibido > firma && cedula > recibido && contrato > cedula,
                "Signature lines must keep their order");

        // No line containing just a dot between the signature lines
        for (String between : new String[] {
                text.substring(firma, recibido),
                text.substring(recibido, cedula),
                text.substring(cedula, contrato) }) {
            assertFalse(between.contains("\n.\n"),
                    "Filler dot lines must be gone (found: '" + between.trim() + "')");
        }
    }

    @Test
    void render_individualInvoice_claimsSriValidity() {
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.orderId = "OV-20261202161013-236";
        data.invoiceId = "001-001-000000123";
        data.bulkInvoice = false;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("DOCUMENTO CON VALIDEZ TRIBUTARIA"));
        assertTrue(text.contains("DESCARGA DE FACTURA EN"));
        assertFalse(text.contains("CONSOLIDADO"),
                "A normal sale must not talk about the bulk settlement");
    }

    @Test
    void render_bulkInvoice_pointsToTheSettlementInsteadOfTheSri() {
        // Public-sector credit: no individual invoice exists (it is invoiced in
        // the contract's bulk settlement), so promising an SRI download would
        // be a lie on the paper.
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.orderId = "OV-20261202161013-236";
        data.invoiceId = null;
        data.contractCode = "IC-CNT-2026- 006/RG6";
        data.bulkInvoice = true;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("SE FACTURA EN EL CONSOLIDADO DEL CONTRATO"));
        assertFalse(text.contains("DOCUMENTO CON VALIDEZ TRIBUTARIA"));
        assertFalse(text.contains("DESCARGA DE FACTURA EN"));
        // The rest of the ticket is untouched
        assertTrue(text.contains("DESPACHO: OV-20261202161013-236"));
        assertTrue(text.contains("GRACIAS POR SU COMPRA"));
        assertFalse(text.contains("{/bulk}"), "Conditional tags must never be printed");
        assertFalse(text.contains("{#bulk}"), "Conditional tags must never be printed");
    }

    @Test
    void render_subsidyBlockDoesNotSwallowTheNextBlock() {
        // Regression: "{/subsidy_amount}" shared a line with the next block, so
        // skipConditional swallowed it whenever there was no subsidy (the usual
        // case) and "DOCUMENTO CON VALIDEZ TRIBUTARIA" never reached the paper.
        ReceiptBuilder.FuelReceiptData data = minimalData();
        data.invoiceId = "001-001-000000123";
        data.subsidyAmount = null;

        byte[] receipt = renderer.render(data);
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("DOCUMENTO CON VALIDEZ TRIBUTARIA"),
                "Tax-validity line must print even without subsidy");
    }

    @Test
    void saveAndLoadTemplate() throws IOException {
        String custom = "[CENTER][BOLD]MI GASOLINERA[/BOLD][/CENTER]\n[CUT]";

        renderer.saveTemplate(custom);

        // Template should update in memory
        assertEquals(custom, renderer.getTemplate());

        // Render should use the new template
        byte[] receipt = renderer.render(minimalData());
        String text = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(text.contains("MI GASOLINERA"));
        assertFalse(text.contains("TOTAL"), "Old template content should not appear");
    }

    @Test
    void resolve_replacesAllKnownPlaceholders() {
        ReceiptBuilder.FuelReceiptData data = new ReceiptBuilder.FuelReceiptData();
        data.locationName = "LOC";
        data.locationAddress = "ADDR";
        data.locationRuc = "RUC123";
        data.date = "01/01";
        data.time = "12:00";
        data.dispenserId = 99;
        data.hoseId = 7;
        data.grade = "DIESEL";
        data.volume = "100.00";
        data.unitPrice = "0.75";
        data.amount = "75.00";
        data.paymentMethod = "QR";
        data.customerName = "Cliente";
        data.plate = "PLACA";
        data.invoiceId = "INV";
        data.invoiceAuth = "AUTH";

        // Use a line with all placeholders
        String line = "{{location_name}}|{{dispenser_id}}|{{grade}}|{{volume}}|{{amount}}|{{payment_method}}|{{customer_name}}|{{invoice_id}}";
        String resolved = renderer.resolve(line, data);

        assertTrue(resolved.contains("LOC"));
        assertTrue(resolved.contains("99"));
        assertTrue(resolved.contains("DIESEL"));
        assertTrue(resolved.contains("100.00"));
        assertTrue(resolved.contains("75.00"));
        assertTrue(resolved.contains("QR"));
    }

    @Test
    void resolve_nullFieldsBecomeEmpty() {
        ReceiptBuilder.FuelReceiptData data = new ReceiptBuilder.FuelReceiptData();
        data.locationName = null;

        String resolved = renderer.resolve("{{location_name}}|{{customer_name}}", data);

        assertEquals("GASOLINERA|", resolved);
    }

    // ── Helpers ──────────────────────────────────────────────

    /** Printed text without ESC/POS control bytes, for assertions on what the paper shows. */
    private static String printedText(byte[] receipt) {
        String raw = new String(receipt, java.nio.charset.StandardCharsets.UTF_8);
        return raw.replaceAll("[\\x00-\\x1f]", "");
    }

    private ReceiptBuilder.FuelReceiptData minimalData() {
        ReceiptBuilder.FuelReceiptData data = new ReceiptBuilder.FuelReceiptData();
        data.locationName = "TEST";
        data.dispenserId = 1;
        data.hoseId = 1;
        data.grade = "SUPER";
        data.volume = "10.00";
        data.unitPrice = "1.00";
        data.amount = "10.00";
        data.paymentMethod = "EFECTIVO";
        return data;
    }

    private boolean containsSequence(byte[] haystack, byte[] needle) {
        for (int i = 0; i <= haystack.length - needle.length; i++) {
            boolean match = true;
            for (int j = 0; j < needle.length; j++) {
                if (haystack[i + j] != needle[j]) {
                    match = false;
                    break;
                }
            }
            if (match) return true;
        }
        return false;
    }
}
