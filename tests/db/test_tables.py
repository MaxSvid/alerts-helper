import psycopg
import pytest

USER = 111111111


def add_user(db):
    db.execute("INSERT INTO bot_users (telegram_id, username) VALUES (%s, %s)", (USER, "tester"))


def add_wallet(db, address) -> int:
    row = db.execute(
        "INSERT INTO wallets (address) VALUES (%s) RETURNING id", (address,)
    ).fetchone()
    return row[0]


def track(db, wallet_id, label):
    db.execute(
        "INSERT INTO tracked_wallets (telegram_id, wallet_id, label) VALUES (%s, %s, %s)",
        (USER, wallet_id, label),
    )


@pytest.mark.parametrize("label", ["", " Whale", "Whale "])
def test_blank_or_padded_label_is_rejected(bot_db, label):
    add_user(bot_db)
    wallet = add_wallet(bot_db, "0x" + "1" * 40)

    with pytest.raises(psycopg.errors.CheckViolation) as caught:
        with bot_db.transaction():
            track(bot_db, wallet, label)

    assert caught.value.diag.constraint_name == "tracked_wallets_label_format"


def test_many_wallets_without_a_label_are_allowed(bot_db):
    add_user(bot_db)
    track(bot_db, add_wallet(bot_db, "0x" + "1" * 40), None)
    track(bot_db, add_wallet(bot_db, "0x" + "2" * 40), None)

    count = bot_db.execute(
        "SELECT count(*) FROM tracked_wallets WHERE telegram_id = %s AND label IS NULL",
        (USER,),
    ).fetchone()[0]
    assert count == 2


def test_new_tables_get_the_bot_rights_automatically(owner_db, bot_user):
    owner_db.execute("CREATE TABLE telegram_bot.future_table (id int)")

    def bot_has(right):
        return owner_db.execute(
            "SELECT has_table_privilege(%s, 'telegram_bot.future_table', %s)",
            (bot_user, right),
        ).fetchone()[0]

    for right in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        assert bot_has(right), f"bot is missing {right}"
    assert not bot_has("TRUNCATE")
