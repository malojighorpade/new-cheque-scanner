def build_final_row(extracted_data, validation_result, source_file):
    """
    Merge extracted cheque fields + validation result into a flat dict
    ready for DataFrame/Excel export.
    """
    return {
        "source_file":       source_file,

        # ── Extracted fields ──
        "bank_name":         extracted_data.get("bank_name"),
        "date":              extracted_data.get("date"),
        "payee_name":        extracted_data.get("payee_name"),
        "amount_numeric":    extracted_data.get("amount_numeric"),
        "amount_words":      extracted_data.get("amount_words"),
        "cheque_number":     extracted_data.get("cheque_number"),
        "account_number":    extracted_data.get("account_number"),
        "ifsc_code":         extracted_data.get("ifsc_code"),
        "signature_above_name": extracted_data.get("signature_above_name"),  # Optional
        "signature_present": extracted_data.get("signature_present"),

        # ── Validation results ──
        "is_valid":          validation_result.get("is_valid"),
        "confidence_score":  validation_result.get("confidence_score"),
        "confidence_level":  validation_result.get("confidence_level"),
        "error_flags":       validation_result.get("errors"),   # human-readable error list
    }
