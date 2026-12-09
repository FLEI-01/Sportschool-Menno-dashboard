from app import app, create_chart_base64, evaluate_climate, generate_sample_reading


def test_evaluate_climate():
    assert evaluate_climate(20.0, 50.0) == "Optimaal"
    assert evaluate_climate(25.5, 45.0) == "Te warm"
    assert evaluate_climate(21.0, 72.0) == "Te vochtig"


def test_generate_sample_reading():
    reading = generate_sample_reading()
    assert "temperatuur" in reading
    assert "luchtvochtigheid" in reading
    assert 15.0 <= reading["temperatuur"] <= 30.0


def test_create_chart_base64():
    img_str = create_chart_base64(["12:00", "12:01"], [20.1, 20.4], "Test", "°C", "#000000")
    assert isinstance(img_str, str)
    assert len(img_str) > 100


def test_index_route():
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"Menno Sportschool" in response.data


def test_api_charts_route():
    client = app.test_client()
    response = client.get("/api/charts")
    assert response.status_code == 200
    json_data = response.get_json()
    assert "temp_chart" in json_data
    assert "hum_chart" in json_data
    assert "measurements" in json_data
