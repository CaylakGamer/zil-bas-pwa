TEMPLATES = {
    "klasik_no14": {
        "id": "klasik_no14",
        "group": "klasik",
        "mode": "cctv_mix",
        "label": "Yılbaşı — No: 14 (Klasik)",
        "file": "template_master.mp4",
        "slots": ["Sol Çocuk", "Sağ Çocuk"],
    },
    "akim_ee": {
        "id": "akim_ee",
        "group": "akim",
        "mode": "raw_swap",
        "label": "Erkek + Erkek",
        "file": "template_akim_cocuk.mp4",
        "slots": ["Öndeki Kişi (Erkek)", "Arkadaki Kişi (Erkek)"],
    },
    "akim_ek": {
        "id": "akim_ek",
        "group": "akim",
        "mode": "raw_swap",
        "label": "Erkek + Kız",
        "file": "template_akim_ek.mp4",
        "slots": ["Öndeki Kişi (Erkek)", "Arkadaki Kişi (Kız)"],
    },
    "akim_kk": {
        "id": "akim_kk",
        "group": "akim",
        "mode": "raw_swap",
        "label": "Kız + Kız",
        "file": "template_akim_cocuk.mp4",
        "slots": ["Öndeki Kişi (Kız)", "Arkadaki Kişi (Kız)"],
    },
}


def get_template(template_id: str) -> dict | None:
    return TEMPLATES.get(template_id)


def list_public_templates() -> list[dict]:
    return [
        {
            "id": t["id"],
            "group": t["group"],
            "mode": t["mode"],
            "label": t["label"],
            "slots": t["slots"],
        }
        for t in TEMPLATES.values()
    ]