from app.core.security import hash_password, verify_password


def test_password_hash_is_salted_and_verifiable() -> None:
    first = hash_password("citizen-password")
    second = hash_password("citizen-password")

    assert first != second
    assert verify_password("citizen-password", first)
    assert not verify_password("incorrect-password", first)
