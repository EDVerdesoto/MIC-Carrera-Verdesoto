from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


URL_AUDITAI = "http://localhost:5173"


def test_auditai_muestra_formulario_de_login() -> None:
    options = Options()
    options.add_argument("--start-maximized")

    driver = webdriver.Chrome(options=options)

    try:
        driver.get(URL_AUDITAI)

        password_input = WebDriverWait(driver, 15).until(
            EC.visibility_of_element_located(
                (By.CSS_SELECTOR, 'input[type="password"]')
            )
        )

        assert password_input.is_displayed()
        assert driver.current_url.startswith(URL_AUDITAI)

    finally:
        driver.quit()