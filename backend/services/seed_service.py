SEED_DATA = {
    "rice": ["IR64", "MTU1010", "BPT 5204"],
    "wheat": ["HD 2967", "PBW 550"],
    "maize": ["DHM 117", "Ganga 5"],
    "cotton": ["Bt Cotton", "RCH 134"]
}

def get_seed_recommendation(crop):
    if not crop:
        return ["No seeds found"]
        
    crop = crop.lower()
    return SEED_DATA.get(crop, ["No seeds found"])
