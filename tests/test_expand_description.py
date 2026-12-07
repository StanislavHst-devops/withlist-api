from models import WishList


def test_old_rows_fall_back_to_legacy_description():
    wishlist = WishList(title="old row", legacy_description="original")

    assert wishlist.description == "original"
    assert {column.name for column in WishList.__table__.columns} >= {
        "description", "details"
    }


def test_new_rows_write_both_columns_for_app_rollback():
    wishlist = WishList(title="new row", description="same value")

    assert wishlist.legacy_description == "same value"
    assert wishlist.details == "same value"
    assert wishlist.description == "same value"
