from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class StandardizedTestInfo:
    raw_name: str
    standardized_name: str
    standardized_code: Optional[str]
    suggested_category: Optional[str]


# Extensible mapping of common clinical test abbreviations and aliases
# to canonical test names, codes, and categories.
STANDARD_TEST_MAP: dict[str, tuple[str, str, str]] = {
    "cbc": ("Complete Blood Count", "CBC", "Hematology"),
    "complete blood count": ("Complete Blood Count", "CBC", "Hematology"),
    "hb": ("Hemoglobin", "HB", "Hematology"),
    "hgb": ("Hemoglobin", "HB", "Hematology"),
    "hemoglobin": ("Hemoglobin", "HB", "Hematology"),
    "haemoglobin": ("Hemoglobin", "HB", "Hematology"),
    "fbs": ("Fasting Blood Sugar", "FBS", "Biochemistry"),
    "fasting blood sugar": ("Fasting Blood Sugar", "FBS", "Biochemistry"),
    "fasting glucose": ("Fasting Blood Sugar", "FBS", "Biochemistry"),
    "rbs": ("Random Blood Sugar", "RBS", "Biochemistry"),
    "random blood sugar": ("Random Blood Sugar", "RBS", "Biochemistry"),
    "random glucose": ("Random Blood Sugar", "RBS", "Biochemistry"),
    "ppbs": ("Post-Prandial Blood Sugar", "PPBS", "Biochemistry"),
    "post prandial blood sugar": ("Post-Prandial Blood Sugar", "PPBS", "Biochemistry"),
    "hba1c": ("Glycated Hemoglobin (HbA1c)", "HBA1C", "Biochemistry"),
    "bp": ("Blood Pressure", "BP", "Vitals"),
    "blood pressure": ("Blood Pressure", "BP", "Vitals"),
    "spo2": ("Oxygen Saturation (SpO2)", "SPO2", "Vitals"),
    "oxygen saturation": ("Oxygen Saturation (SpO2)", "SPO2", "Vitals"),
    "ecg": ("Electrocardiogram (ECG)", "ECG", "Cardiology"),
    "ekg": ("Electrocardiogram (ECG)", "ECG", "Cardiology"),
    "electrocardiogram": ("Electrocardiogram (ECG)", "ECG", "Cardiology"),
    "creatinine": ("Serum Creatinine", "CREAT", "Renal Function"),
    "serum creatinine": ("Serum Creatinine", "CREAT", "Renal Function"),
    "lft": ("Liver Function Test", "LFT", "Biochemistry"),
    "liver function test": ("Liver Function Test", "LFT", "Biochemistry"),
    "kft": ("Kidney Function Test", "KFT", "Biochemistry"),
    "rft": ("Kidney Function Test", "KFT", "Biochemistry"),
    "kidney function test": ("Kidney Function Test", "KFT", "Biochemistry"),
    "lipid profile": ("Lipid Profile", "LIPID", "Biochemistry"),
    "tsh": ("Thyroid Stimulating Hormone (TSH)", "TSH", "Endocrinology"),
    "chest x-ray": ("Chest X-Ray", "CXR", "Radiology"),
    "cxr": ("Chest X-Ray", "CXR", "Radiology"),
    "sputum afb": ("Sputum AFB", "AFB", "Microbiology"),
    "afb": ("Sputum AFB", "AFB", "Microbiology"),
    "platelet count": ("Platelet Count", "PLT", "Hematology"),
    "platelets": ("Platelet Count", "PLT", "Hematology"),
    "wbc": ("White Blood Cell Count", "WBC", "Hematology"),
}


def standardize_test_name(
    raw_name: str, provided_category: Optional[str] = None
) -> StandardizedTestInfo:
    """Map a raw test name to a canonical test name without altering clinical values."""
    cleaned = " ".join(raw_name.strip().split())
    lookup_key = cleaned.lower()
    match = STANDARD_TEST_MAP.get(lookup_key)
    if match:
        std_name, std_code, default_category = match
        return StandardizedTestInfo(
            raw_name=cleaned,
            standardized_name=std_name,
            standardized_code=std_code,
            suggested_category=provided_category or default_category,
        )
    return StandardizedTestInfo(
        raw_name=cleaned,
        standardized_name=cleaned,
        standardized_code=None,
        suggested_category=provided_category,
    )
