import io

from tests.conftest import make_docx, make_pdf

API = "/api/v1"


def upload(client, cid, name, data, ctype="application/octet-stream"):
    return client.post(
        f"{API}/resumes/upload",
        data={"candidate_id": str(cid)},
        files={"file": (name, io.BytesIO(data), ctype)},
    )


# ---- candidates ----
def test_register_lowercases_email_and_rejects_duplicates(client, candidate):
    assert candidate["email"] == "arjun.kumar@example.com"
    r = client.post(f"{API}/candidates", json={"full_name": "Other", "email": "ARJUN.KUMAR@example.com"})
    assert r.status_code == 409


def test_register_validation(client):
    assert client.post(f"{API}/candidates", json={"full_name": "A", "email": "nope"}).status_code == 422
    r = client.post(f"{API}/candidates", json={"full_name": "Valid Name", "email": "v@x.io", "phone": "abc"})
    assert r.status_code == 422


def test_get_list_update_candidate(client, candidate):
    cid = candidate["candidate_id"]
    assert client.get(f"{API}/candidates/{cid}").json()["data"]["resumes"] == []
    assert client.get(f"{API}/candidates/9999").status_code == 404
    assert len(client.get(f"{API}/candidates", params={"q": "arjun"}).json()["data"]) == 1
    assert client.get(f"{API}/candidates", params={"q": "zzz"}).json()["data"] == []
    r = client.put(f"{API}/candidates/{cid}", json={"location": "Chennai", "skills": ["Go", "go", " "]})
    assert r.status_code == 200
    assert r.json()["data"]["location"] == "Chennai"
    assert r.json()["data"]["skills"] == ["Go"]
    assert client.put(f"{API}/candidates/{cid}", json={"email": None}).status_code == 422


def test_patch_email_conflict(client, candidate):
    other = client.post(f"{API}/candidates", json={"full_name": "Second One", "email": "s@x.io"}).json()["data"]
    r = client.put(f"{API}/candidates/{other['candidate_id']}", json={"email": candidate["email"]})
    assert r.status_code == 409


# ---- resumes ----
def test_upload_pdf_parses_and_fills_profile(client, candidate):
    r = upload(client, candidate["candidate_id"], "cv.pdf", make_pdf())
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert d["parse_status"] == "PARSED"
    assert d["storage_path"].startswith(f"temporary/{candidate['candidate_id']}/")
    assert d["parsed_data"]["email_matches_profile"] is True
    profile = client.get(f"{API}/candidates/{candidate['candidate_id']}").json()["data"]
    assert "Python" in profile["skills"]
    assert profile["phone"]
    assert profile["resumes"][0]["resume_id"] == d["resume_id"]


def test_upload_docx(client, candidate):
    r = upload(client, candidate["candidate_id"], "cv.DOCX", make_docx())
    assert r.status_code == 201
    assert r.json()["data"]["parse_status"] == "PARSED"


def test_upload_does_not_overwrite_user_entered_fields(client, candidate):
    client.put(f"{API}/candidates/{candidate['candidate_id']}", json={"skills": ["Rust"], "phone": "+1 555 123 4567"})
    upload(client, candidate["candidate_id"], "cv.pdf", make_pdf())
    p = client.get(f"{API}/candidates/{candidate['candidate_id']}").json()["data"]
    assert p["skills"] == ["Rust"] and p["phone"] == "+1 555 123 4567"


def test_upload_rejections(client, candidate):
    cid = candidate["candidate_id"]
    assert upload(client, cid, "cv.txt", b"hello").status_code == 415
    assert upload(client, cid, "cv.pdf", b"").status_code == 400
    assert upload(client, cid, "fake.pdf", b"MZ not a pdf").status_code == 400
    assert upload(client, cid, "fake.docx", b"not a zip").status_code == 400
    assert upload(client, 9999, "cv.pdf", make_pdf()).status_code == 404


def test_upload_too_large(client, candidate, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "max_upload_size_mb", 1)
    big = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 10)
    assert upload(client, candidate["candidate_id"], "big.pdf", big).status_code == 413


def test_upload_unreadable_pdf_is_saved_as_failed(client, candidate):
    r = upload(client, candidate["candidate_id"], "bad.pdf", b"%PDF-1.4\nbroken")
    assert r.status_code == 201
    d = r.json()["data"]
    assert d["parse_status"] == "FAILED" and d["parse_error"]


def test_get_and_download_resume(client, candidate):
    pdf = make_pdf()
    d = upload(client, candidate["candidate_id"], "cv.pdf", pdf).json()["data"]
    rid = d["resume_id"]
    full = client.get(f"{API}/resumes/{rid}").json()["data"]
    assert "ARJUN KUMAR" in full["raw_text"]
    r = client.get(f"{API}/resumes/{rid}/download")
    assert r.status_code == 200
    assert r.content == pdf
    assert r.headers["content-type"] == "application/pdf"
    assert 'filename="cv.pdf"' in r.headers["content-disposition"]
    assert client.get(f"{API}/resumes/9999/download").status_code == 404


def test_download_missing_file_returns_404(client, candidate, tmp_path):
    d = upload(client, candidate["candidate_id"], "cv.pdf", make_pdf()).json()["data"]
    (tmp_path / "resumes" / d["storage_path"]).unlink()
    assert client.get(f"{API}/resumes/{d['resume_id']}/download").status_code == 404


# ---- applications ----
def test_apply_defaults_to_latest_resume(client, candidate):
    cid = candidate["candidate_id"]
    upload(client, cid, "old.pdf", make_pdf())
    new = upload(client, cid, "new.docx", make_docx()).json()["data"]
    r = client.post(f"{API}/applications", json={"candidate_id": cid, "job_id": 7, "cover_letter": "Hi"})
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert d["resume_id"] == new["resume_id"] and d["status"] == "APPLIED"


def test_apply_errors(client, candidate):
    cid = candidate["candidate_id"]
    assert client.post(f"{API}/applications", json={"candidate_id": 999, "job_id": 1}).status_code == 404
    assert client.post(f"{API}/applications", json={"candidate_id": cid, "job_id": 1}).status_code == 201
    assert client.post(f"{API}/applications", json={"candidate_id": cid, "job_id": 1}).status_code == 409
    other = client.post(f"{API}/candidates", json={"full_name": "Second One", "email": "s@x.io"}).json()["data"]
    foreign = upload(client, other["candidate_id"], "o.pdf", make_pdf()).json()["data"]
    r = client.post(f"{API}/applications", json={"candidate_id": cid, "job_id": 2, "resume_id": foreign["resume_id"]})
    assert r.status_code == 400


def test_list_filter_and_status_update(client, candidate):
    cid = candidate["candidate_id"]
    a = client.post(f"{API}/applications", json={"candidate_id": cid, "job_id": 1}).json()["data"]
    client.post(f"{API}/applications", json={"candidate_id": cid, "job_id": 2})
    assert len(client.get(f"{API}/applications", params={"candidate_id": cid}).json()["data"]) == 2
    assert len(client.get(f"{API}/applications", params={"job_id": 2}).json()["data"]) == 1
    r = client.patch(f"{API}/applications/{a['application_id']}/status", json={"status": "shortlisted"})
    assert r.json()["data"]["status"] == "SHORTLISTED"
    assert len(client.get(f"{API}/applications", params={"status": "shortlisted"}).json()["data"]) == 1
    assert client.patch(f"{API}/applications/{a['application_id']}/status", json={"status": "bogus"}).status_code == 422
    assert client.get(f"{API}/applications/9999").status_code == 404


# ---- team response / error format ----
def test_error_format_matches_team_contract(client):
    r = client.get(f"{API}/candidates/9999")
    assert r.status_code == 404
    assert r.json() == {"success": False, "message": "Candidate not found.", "data": None}
    r = client.post(f"{API}/candidates", json={"full_name": "A", "email": "nope"})
    body = r.json()
    assert r.status_code == 422 and body["success"] is False and body["data"] is None
    assert "email" in body["message"]


def test_success_format_and_id_names(client, candidate):
    assert set(candidate) >= {"candidate_id", "full_name", "email"} and "id" not in candidate
