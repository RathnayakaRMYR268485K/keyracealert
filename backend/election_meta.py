"""Static reference data for the 2024 Sri Lankan Presidential Election desk.

The district list, polling-division names and the 22 + 160 = 182 result
structure follow the Election Commission of Sri Lanka layout.  Registered voter
counts and district vote shares are *approximate calibration values* used by the
fallback generator only; they are not official results.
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
CANDIDATE_COLORS = {
    "akd": "#E4002B",
    "sajith": "#00A651",
    "ranil": "#FFB81C",
    "namal": "#9B59B6",
    "others": "#8A9BB0",
}
VOTE_COLUMNS = ["akd_votes", "sajith_votes", "ranil_votes", "namal_votes", "others_votes"]

# district -> (approx registered voters, [akd, sajith, ranil, namal, others] share, polling divisions)
DISTRICTS: dict[str, dict] = {
    "Colombo": {"registered": 1_765_351, "shares": [0.47, 0.27, 0.20, 0.02, 0.04], "divisions": [
        "Colombo North", "Colombo Central", "Borella", "Colombo East", "Colombo West", "Dehiwala",
        "Ratmalana", "Kolonnawa", "Kotte", "Kaduwela", "Avissawella", "Homagama", "Maharagama",
        "Kesbewa", "Moratuwa"]},
    "Gampaha": {"registered": 1_881_129, "shares": [0.51, 0.24, 0.19, 0.02, 0.04], "divisions": [
        "Wattala", "Negombo", "Katana", "Divulapitiya", "Mirigama", "Minuwangoda", "Attanagalla",
        "Gampaha", "Ja-Ela", "Mahara", "Dompe", "Biyagama", "Kelaniya"]},
    "Kalutara": {"registered": 1_024_244, "shares": [0.50, 0.26, 0.18, 0.02, 0.04], "divisions": [
        "Panadura", "Bandaragama", "Horana", "Bulathsinhala", "Mathugama", "Kalutara", "Beruwala",
        "Agalawatta"]},
    "Kandy": {"registered": 1_191_399, "shares": [0.38, 0.33, 0.22, 0.02, 0.05], "divisions": [
        "Galagedara", "Harispattuwa", "Pathadumbara", "Uda Dumbara", "Teldeniya", "Kundasale",
        "Hewaheta", "Senkadagala", "Mahanuwara", "Yatinuwara", "Udunuwara", "Gampola", "Nawalapitiya"]},
    "Matale": {"registered": 429_991, "shares": [0.44, 0.31, 0.18, 0.03, 0.04], "divisions": [
        "Dambulla", "Laggala", "Matale", "Rattota"]},
    "Nuwara Eliya": {"registered": 605_292, "shares": [0.21, 0.43, 0.29, 0.02, 0.05], "divisions": [
        "Nuwara Eliya-Maskeliya", "Kotmale", "Hanguranketha", "Walapane"]},
    "Galle": {"registered": 903_163, "shares": [0.50, 0.26, 0.17, 0.03, 0.04], "divisions": [
        "Balapitiya", "Ambalangoda", "Karandeniya", "Bentara-Elpitiya", "Hiniduma", "Baddegama",
        "Ratgama", "Galle", "Akmeemana", "Habaraduwa"]},
    "Matara": {"registered": 686_175, "shares": [0.52, 0.24, 0.16, 0.04, 0.04], "divisions": [
        "Deniyaya", "Hakmana", "Akuressa", "Kamburupitiya", "Devinuwara", "Matara", "Weligama"]},
    "Hambantota": {"registered": 520_940, "shares": [0.51, 0.24, 0.12, 0.08, 0.05], "divisions": [
        "Mulkirigala", "Beliatta", "Tangalle", "Tissamaharama"]},
    "Jaffna": {"registered": 593_187, "shares": [0.07, 0.28, 0.20, 0.01, 0.44], "divisions": [
        "Kayts", "Vaddukoddai", "Kankesanthurai", "Manipay", "Kopay", "Udupiddy", "Point Pedro",
        "Chavakachcheri", "Nallur", "Jaffna", "Kilinochchi"]},
    "Vanni": {"registered": 306_081, "shares": [0.10, 0.47, 0.24, 0.01, 0.18], "divisions": [
        "Mannar", "Vavuniya", "Mullaitivu"]},
    "Batticaloa": {"registered": 449_686, "shares": [0.06, 0.50, 0.22, 0.01, 0.21], "divisions": [
        "Kalkudah", "Batticaloa", "Paddiruppu"]},
    "Digamadulla": {"registered": 555_432, "shares": [0.28, 0.44, 0.19, 0.02, 0.07], "divisions": [
        "Ampara", "Sammanthurai", "Kalmunai", "Pothuvil"]},
    "Trincomalee": {"registered": 315_925, "shares": [0.20, 0.49, 0.18, 0.02, 0.11], "divisions": [
        "Seruwila", "Trincomalee", "Muttur"]},
    "Kurunegala": {"registered": 1_417_226, "shares": [0.47, 0.30, 0.16, 0.03, 0.04], "divisions": [
        "Galgamuwa", "Nikaweratiya", "Yapahuwa", "Hiriyala", "Wariyapola", "Panduwasnuwara",
        "Bingiriya", "Katugampola", "Kuliyapitiya", "Dambadeniya", "Polgahawela", "Kurunegala",
        "Mawathagama", "Dodangaslanda"]},
    "Puttalam": {"registered": 663_673, "shares": [0.41, 0.34, 0.18, 0.02, 0.05], "divisions": [
        "Puttalam", "Anamaduwa", "Chilaw", "Nattandiya", "Wennappuwa"]},
    "Anuradhapura": {"registered": 741_862, "shares": [0.52, 0.31, 0.11, 0.02, 0.04], "divisions": [
        "Medawachchiya", "Horowpothana", "Anuradhapura East", "Anuradhapura West", "Kalawewa",
        "Mihintale", "Kekirawa"]},
    "Polonnaruwa": {"registered": 351_302, "shares": [0.50, 0.31, 0.12, 0.03, 0.04], "divisions": [
        "Minneriya", "Medirigiriya", "Polonnaruwa"]},
    "Badulla": {"registered": 705_772, "shares": [0.38, 0.35, 0.20, 0.03, 0.04], "divisions": [
        "Mahiyanganaya", "Wiyaluwa", "Passara", "Badulla", "Hali-Ela", "Uva-Paranagama", "Welimada",
        "Bandarawela", "Haputale"]},
    "Monaragala": {"registered": 399_166, "shares": [0.47, 0.33, 0.13, 0.03, 0.04], "divisions": [
        "Bibile", "Moneragala", "Wellawaya"]},
    "Ratnapura": {"registered": 923_736, "shares": [0.45, 0.33, 0.16, 0.03, 0.03], "divisions": [
        "Eheliyagoda", "Ratnapura", "Pelmadulla", "Balangoda", "Rakwana", "Nivithigala", "Kalawana",
        "Kolonna"]},
    "Kegalle": {"registered": 709_622, "shares": [0.45, 0.32, 0.18, 0.02, 0.03], "divisions": [
        "Dedigama", "Galigamuwa", "Kegalle", "Rambukkana", "Mawanella", "Aranayaka", "Yatiyanthota",
        "Ruwanwella", "Deraniyagala"]},
}

TOTAL_RESULTS = 182
TOTAL_DISTRICTS = 22


def district_total_results(district: str) -> int:
    """Polling divisions + 1 postal result for the district."""
    return len(DISTRICTS[district]["divisions"]) + 1
