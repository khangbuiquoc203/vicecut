from vicecut.domain.topics import mentions_gta6


def test_gta6_titles_match() -> None:
    assert mentions_gta6("Live GTA 6 cùng anh em")
    assert mentions_gta6("GTA VI — Vice City")
    assert mentions_gta6("gtavi speedrun")
    assert mentions_gta6("Grand Theft Auto VI ngày đầu")


def test_other_games_do_not_match() -> None:
    assert not mentions_gta6("Leo rank Valorant cực căng")
    assert not mentions_gta6("GTA 5 online")
    assert not mentions_gta6("GTA V roleplay")
    assert not mentions_gta6("gta viking")
