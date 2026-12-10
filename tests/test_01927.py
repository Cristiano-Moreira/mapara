"""Tests for 1.0.0rc11: uploads that are no longer stored do not stop Mapará."""
from streamlit.runtime.uploaded_file_manager import DeletedFile

from conftest import ROOT


class _Upload:
    """Stands in for a Streamlit UploadedFile."""
    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


def test_deleted_file_placeholders_are_skipped():
    """A friend's Windows report (rc10): AttributeError: 'DeletedFile' object
    has no attribute 'name', in saved_uploads, at the start of every redraw.
    Streamlit leaves DeletedFile placeholders in the uploader's session value
    when an upload is no longer stored (tab reloaded, file removed while the
    page redrew)."""
    from mapara.ui.data import UPLOAD_DIR, saved_uploads
    UPLOAD_DIR.mkdir(exist_ok=True)
    paths = saved_uploads([DeletedFile("gone"),
                           _Upload("kept_rc11.csv", b"Species,Lat,Long\nAus bus,-1,-50\n"),
                           None])
    assert [p.name for p in paths] == ["kept_rc11.csv"]
    assert (UPLOAD_DIR / "kept_rc11.csv").read_bytes().startswith(b"Species")
    assert saved_uploads([DeletedFile("a"), DeletedFile("b")]) == []


def test_an_upload_name_never_leaves_the_uploads_folder():
    from mapara.ui.data import UPLOAD_DIR, saved_uploads
    UPLOAD_DIR.mkdir(exist_ok=True)
    [p] = saved_uploads([_Upload("../outside_rc11.csv", b"x")])
    assert p.parent == UPLOAD_DIR and not (ROOT / "outside_rc11.csv").exists()
    p.unlink()
