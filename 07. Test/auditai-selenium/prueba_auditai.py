from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By


URL_AUDITAI = "http://localhost:5173"  # Cambia el puerto si es necesario


def main() -> None:
    options = Options()
    options.add_argument("--start-maximized")

    driver = webdriver.Chrome(options=options)
    wait = WebDriverWait(driver, 15)

    try:
        driver.get(URL_AUDITAI)

        # Espera a que aparezca algún campo de contraseña.
        password_input = wait.until(
            EC.visibility_of_element_located(
                (By.CSS_SELECTOR, 'input[type="password"]')
            )
        )

        print(f"Título: {driver.title}")
        print(f"URL actual: {driver.current_url}")
        print("Formulario de inicio de sesión encontrado correctamente.")
        print(f"Campo encontrado: {password_input.tag_name}")

        input("Presiona Enter para cerrar el navegador...")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()