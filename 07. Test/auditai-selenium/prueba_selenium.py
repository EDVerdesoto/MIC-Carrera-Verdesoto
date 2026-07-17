from selenium import webdriver
from selenium.webdriver.chrome.options import Options


def main() -> None:
    options = Options()
    options.add_argument("--start-maximized")

    driver = webdriver.Chrome(options=options)

    try:
        driver.get("https://example.com")

        print(f"Título: {driver.title}")
        print(f"URL: {driver.current_url}")

        input("Presiona Enter para cerrar el navegador...")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()