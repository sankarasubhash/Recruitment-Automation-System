import pytest

from app.services.storage_service import LocalStorage, StorageError


def test_save_read_exists_delete(tmp_path):
    s = LocalStorage(tmp_path)
    s.save("temporary/1/a.pdf", b"data")
    assert s.exists("temporary/1/a.pdf")
    assert s.read("temporary/1/a.pdf") == b"data"
    s.delete("temporary/1/a.pdf")
    assert not s.exists("temporary/1/a.pdf")


@pytest.mark.parametrize("key", ["../evil.txt", "/etc/passwd", "a/../../evil"])
def test_path_traversal_blocked(tmp_path, key):
    with pytest.raises(StorageError):
        LocalStorage(tmp_path).save(key, b"x")
