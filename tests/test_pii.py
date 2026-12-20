from backend.pii import contains_pii, mask_pii

NOTE = ("Observer Mr. Kasun Perera (NIC 198734501234, old NIC 872345678V, mobile 077 123 4567, "
        "alt +94 71 234 5678, kasun.perera@observer-mail.lk, vehicle WP CAB-1234) reports a smooth count.")


def test_masks_all_sri_lankan_pii():
    r = mask_pii(NOTE)
    for secret in ["198734501234", "872345678V", "077 123 4567", "+94 71 234 5678",
                   "kasun.perera@observer-mail.lk", "WP CAB-1234", "Kasun Perera"]:
        assert secret not in r.masked
    assert r.entities == {"EMAIL": 1, "NIC": 2, "PHONE": 2, "VEHICLE": 1, "NAME": 1}
    assert "[NIC_1]" in r.masked and r.mapping["[NIC_1]"] == "198734501234"
    assert not contains_pii(r.masked)


def test_vote_counts_are_not_masked():
    text = "AKD polled 27,553 votes (39.97%) with turnout 74.3 in 2024"
    assert mask_pii(text).masked == text


def test_every_dataset_note_is_fully_masked():
    from backend import data_loader as dl
    for note in dl.load_sequence()["synthetic_observer_note"]:
        assert not contains_pii(mask_pii(note).masked), note
