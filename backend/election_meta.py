"""Static reference data for the 2024 Sri Lankan Presidential Election desk.

The district list, polling-division names and the 22 + 160 = 182 result
structure follow the Election Commission of Sri Lanka layout (names as published by
Ada Derana's 2024 results site). Registered-voter totals are the 2024 electors per
district (divisions + postal). The `shares` values are approximate calibration values
used only by the offline synthetic generator (`--synthetic`).
"""

from __future__ import annotations

CANDIDATES = {
    "akd": "Anura Kumara Dissanayake",
    "sajith": "Sajith Premadasa",
    "ranil": "Ranil Wickremesinghe",
    "namal": "Namal Rajapaksa",
    "others": "Others",
}
CANDIDATE_SHORT = {
    "akd": "AKD (NPP)",
    "sajith": "SAJITH (SJB)",
    "ranil": "RANIL (IND)",
    "namal": "NAMAL (SLPP)",
    "others": "OTHERS",
}
CANDIDATE_SURNAME = {
    "akd": "Dissanayake",
    "sajith": "Premadasa",
    "ranil": "Wickremesinghe",
    "namal": "Rajapaksa",
    "others": "Others",
}
# CNN-style desk palette: AKD red, Sajith yellow, Ranil orange, Namal pink, Others ash grey
CANDIDATE_COLORS = {
    "akd": "#D71920",
    "sajith": "#FFD200",
    "ranil": "#F7861E",
    "namal": "#E8458B",
    "others": "#A7A9AC",
}
# text colour that stays readable on each candidate colour (yellow and ash need dark text)
CANDIDATE_TEXT_COLORS = {"akd": "#FFFFFF", "sajith": "#111111", "ranil": "#FFFFFF", "namal": "#FFFFFF",
                         "others": "#111111"}
# Key Race Alert rows: (first line, big second line, party badge, tag)
CANDIDATE_CARD = {
    "akd": ("ANURA KUMARA", "DISSANAYAKE", "NPP", ""),
    "sajith": ("SAJITH", "PREMADASA", "SJB", ""),
    "ranil": ("RANIL", "WICKREMESINGHE", "IND", "INCUMBENT"),
    "namal": ("NAMAL", "RAJAPAKSA", "SLPP", ""),
    "others": ("ALL OTHER", "CANDIDATES", "", ""),
}
CANDIDATE_INITIALS = {"akd": "AKD", "sajith": "SP", "ranil": "RW", "namal": "NR", "others": "OTH"}
VOTE_COLUMNS = ["akd_votes", "sajith_votes", "ranil_votes", "namal_votes", "others_votes"]

# district -> (approx registered voters, [akd, sajith, ranil, namal, others] share, polling divisions)
DISTRICTS: dict[str, dict] = {
    "Colombo": {"registered": 1_765_351, "shares": [0.47, 0.27, 0.20, 0.02, 0.04], "divisions": [
        "Avissawella", "Dehiwala", "Homagama", "Colombo Central", "Colombo East", "Colombo West",
        "Colombo North", "Borella", "Kaduwela", "Kotte", "Kolonnawa", "Ratmalana", "Moratuwa",
        "Kesbewa", "Maharagama"]},
    "Gampaha": {"registered": 1_881_129, "shares": [0.51, 0.24, 0.19, 0.02, 0.04], "divisions": [
        "Attanagalla", "Biyagama", "Katana", "Kelaniya", "Divulapitiya", "Ja-Ela", "Gampaha",
        "Dompe", "Minuwangoda", "Wattala", "Mahara", "Mirigama", "Negombo"]},
    "Kalutara": {"registered": 1_024_244, "shares": [0.50, 0.26, 0.18, 0.02, 0.04], "divisions": [
        "Agalawatta", "Bandaragama", "Horana", "Bulathsinhala", "Kalutara", "Beruwala", "Panadura",
        "Matugama"]},
    "Kandy": {"registered": 1_191_399, "shares": [0.38, 0.33, 0.22, 0.02, 0.05], "divisions": [
        "Galagedara", "Nawalapitiya", "Harispattuwa", "Gampola", "Patha Dumbara", "Kundasale",
        "Hewaheta", "Mahanuwara", "Uda Dumbara", "Teldeniya", "Udunuwara", "Yatinuwara",
        "Senkadagala"]},
    "Matale": {"registered": 429_991, "shares": [0.44, 0.31, 0.18, 0.03, 0.04], "divisions": [
        "Dambulla", "Laggala", "Matale", "Rattota"]},
    "Nuwara Eliya": {"registered": 605_292, "shares": [0.21, 0.43, 0.29, 0.02, 0.05], "divisions": [
        "Walapane", "Hanguranketha", "Nuwara Eliya-Maskeliya", "Kotmale"]},
    "Galle": {"registered": 903_163, "shares": [0.50, 0.26, 0.17, 0.03, 0.04], "divisions": [
        "Akmeemana", "Galle", "Hiniduma", "Habaraduwa", "Karandeniya", "Baddegama",
        "Bentara-Elpitiya", "Balapitiya", "Ambalangoda", "Ratgama"]},
    "Matara": {"registered": 686_175, "shares": [0.52, 0.24, 0.16, 0.04, 0.04], "divisions": [
        "Devinuwara", "Akuressa", "Deniyaya", "Kamburupitiya", "Hakmana", "Matara", "Weligama"]},
    "Hambantota": {"registered": 520_940, "shares": [0.51, 0.24, 0.12, 0.08, 0.05], "divisions": [
        "Beliatta", "Mulkirigala", "Tissamaharama", "Tangalle"]},
    "Jaffna": {"registered": 593_187, "shares": [0.07, 0.28, 0.20, 0.01, 0.44], "divisions": [
        "Chavakachcheri", "Kopay", "Manipay", "Kankesanturai", "Kilinochchi", "Nallur", "Jaffna",
        "Point Pedro", "Kayts", "Udupiddy", "Vaddukkoddai"]},
    "Vanni": {"registered": 306_081, "shares": [0.10, 0.47, 0.24, 0.01, 0.18], "divisions": [
        "Mannar", "Mullaitivu", "Vavuniya"]},
    "Batticaloa": {"registered": 449_686, "shares": [0.06, 0.50, 0.22, 0.01, 0.21], "divisions": [
        "Batticaloa", "Kalkudah", "Padiruppu"]},
    "Digamadulla": {"registered": 555_432, "shares": [0.28, 0.44, 0.19, 0.02, 0.07], "divisions": [
        "Potuvil", "Kalmunai", "Ampara", "Sammanturai"]},
    "Trincomalee": {"registered": 315_925, "shares": [0.20, 0.49, 0.18, 0.02, 0.11], "divisions": [
        "Trincomalee", "Seruwila", "Mutur"]},
    "Kurunegala": {"registered": 1_417_226, "shares": [0.47, 0.30, 0.16, 0.03, 0.04], "divisions": [
        "Dambadeniya", "Galgamuwa", "Bingiriya", "Dodangaslanda", "Kuliyapitiya", "Kurunegala",
        "Katugampola", "Mawathagama", "Polgahawela", "Panduwasnuwara", "Nikaweratiya", "Hiriyala",
        "Yapahuwa", "Wariyapola"]},
    "Puttalam": {"registered": 663_673, "shares": [0.41, 0.34, 0.18, 0.02, 0.05], "divisions": [
        "Nattandiya", "Anamaduwa", "Puttalam", "Chillaw", "Wennappuwa"]},
    "Anuradhapura": {"registered": 741_862, "shares": [0.52, 0.31, 0.11, 0.02, 0.04], "divisions": [
        "Kalawewa", "Mihintale", "Medawachchiya", "Horowupotana", "Kekirawa", "Anuradhapura West",
        "Anuradhapura East"]},
    "Polonnaruwa": {"registered": 351_302, "shares": [0.50, 0.31, 0.12, 0.03, 0.04], "divisions": [
        "Polonnaruwa", "Minneriya", "Medirigiriya"]},
    "Badulla": {"registered": 705_772, "shares": [0.38, 0.35, 0.20, 0.03, 0.04], "divisions": [
        "Badulla", "Bandarawela", "Hali-Ela", "Haputale", "Wiyaluwa", "Passara", "Uva-Paranagama",
        "Welimada", "Mahiyangane"]},
    "Monaragala": {"registered": 399_166, "shares": [0.47, 0.33, 0.13, 0.03, 0.04], "divisions": [
        "Bibile", "Moneragala", "Wellawaya"]},
    "Ratnapura": {"registered": 923_736, "shares": [0.45, 0.33, 0.16, 0.03, 0.03], "divisions": [
        "Balangoda", "Kalawana", "Eheliyagoda", "Nivitigala", "Kolonna", "Pelmadulla", "Rakwana",
        "Ratnapura"]},
    "Kegalle": {"registered": 709_622, "shares": [0.45, 0.32, 0.18, 0.02, 0.03], "divisions": [
        "Galigamuwa", "Aranayake", "Deraniyagala", "Dedigama", "Mawanella", "Yatiyantota",
        "Kegalle", "Ruwanwella", "Rambukkana"]},
}

TOTAL_RESULTS = 182
TOTAL_DISTRICTS = 22


def district_total_results(district: str) -> int:
    """Polling divisions + 1 postal result for the district."""
    return len(DISTRICTS[district]["divisions"]) + 1
