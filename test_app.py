from app import app

def test_app_starts():
    response = app.test_client().get("/this-page-does-not-exist")
    assert response.status_code == 404
