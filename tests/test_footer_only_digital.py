import pytest
from playwright.sync_api import Page, expect
import httpx 
import asyncio 
import nest_asyncio

# Применяем патч для обхода ошибки asyncio.run() в Pytest
# Это позволяет запускать асинхронный код внутри синхронного тестового фреймворка
nest_asyncio.apply()

# --- КОНСТАНТЫ ---
BASE_URL = "https://only.digital/"
# Увеличенный таймаут для стабильной проверки внешних ссылок (20 секунд)
LINK_CHECK_TIMEOUT = 20.0 

# --- АСИНХРОННАЯ ФУНКЦИЯ ДЛЯ ПРОВЕРКИ ССЫЛОК ---

async def check_links_async(url_list: list):
    """
    Асинхронно выполняет GET-запросы ко всем URL-адресам в списке 
    и проверяет, что статус-код находится в диапазоне 200-399.
    Все запросы выполняются ОДНОВРЕМЕННО.
    """
    # Создаем асинхронный клиент с перенаправлениями и общим таймаутом
    async with httpx.AsyncClient(timeout=LINK_CHECK_TIMEOUT, follow_redirects=True) as client:
        
        async def check_single_url(url):
            """Функция для проверки одной ссылки."""
            try:
                # Асинхронный GET-запрос
                response = await client.get(url)
                
                # Проверяем, что статус-код 2xx (успешно) или 3xx (редирект)
                status_ok = 200 <= response.status_code < 400
                
                assert status_ok, (
                    f"Ссылка '{url}' вернула статус {response.status_code}. Ожидался 2xx/3xx."
                )
                print(f"✅ OK: {url} ({response.status_code})")
                return True
                
            # Обработка исключений, специфичных для HTTPX (таймауты, ошибки соединения)
            except httpx.ConnectTimeout:
                # Завершаем тест, если не удалось установить соединение в пределах таймаута
                pytest.fail(f"Проверка ссылки {url} не удалась: Таймаут ({LINK_CHECK_TIMEOUT}s) соединения.")
            except httpx.ConnectError as e:
                pytest.fail(f"Проверка ссылки {url} не удалась: Ошибка соединения ({type(e).__name__}: {e}).")
            except Exception as e:
                pytest.fail(f"Проверка ссылки {url} не удалась: Неизвестная ошибка ({type(e).__name__}: {e}).")
        
        # Создаем список асинхронных задач для всех ссылок
        tasks = [check_single_url(url) for url in url_list]
        
        # Запускаем все задачи ОДНОВРЕМЕННО
        await asyncio.gather(*tasks)


# --- ОБЩАЯ ЛОГИКА ТЕСТА (Вспомогательная функция) ---

def run_footer_check(page: Page, url_path: str):
    """
    Общая логика проверки футера и ссылок, применяемая ко всем страницам.
    """
    target_url = f"{BASE_URL}{url_path}"

    print(f"\n--- Тест для страницы: {target_url} ---")
    page.goto(target_url)
    
    # 1. Проверка элементов футера (Playwright)
    footer = page.locator(".Footer_root___6Q28")
    
    # Скролл к футеру и проверка его видимости
    footer.scroll_into_view_if_needed()
    expect(footer).to_be_visible()

    # Проверка ключевых элементов
    expect(footer.locator("a[href^='mailto:hello@only.digital']")).to_be_visible()
    
    start_project_button = footer.locator("button.StartProjectButton_root__jB_Lv")
    expect(start_project_button).to_be_visible(timeout=10000) 
    expect(start_project_button).to_contain_text("Начать проект")
    
    expect(footer.locator(".Socials_socialsWrap__DPtp_ a[href*='t.me']")).to_be_visible()
    expect(footer.locator(".Footer_year__nyNCc")).to_contain_text("© 2014")

    # 2. АСИНХРОННАЯ ПРОВЕРКА РАБОТОСПОСОБНОСТИ ССЫЛОК (Link Checking)
    print("\nПроверка ссылок в футере на 200 OK (АСИНХРОННО)...")
    
    links_to_check = []
    links = footer.locator("a[href]").all()
    ignored_prefixes = ("mailto:", "tel:", "../", "#")
    
    for link in links:
        href = link.get_attribute("href")
        
        # Фильтрация и формирование полного URL
        if not href or href.startswith(ignored_prefixes) or any(c in href for c in 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'):
            continue
            
        if href.startswith('/'):
            full_url = BASE_URL.rstrip('/') + href
        elif href.startswith('http'):
            full_url = href
        else:
            continue
            
        links_to_check.append(full_url)
    
    # Запуск асинхронной функции внутри синхронного контекста (работает благодаря nest_asyncio)
    try:
        asyncio.run(check_links_async(links_to_check))
    except Exception as e:
        pytest.fail(f"Критическая ошибка при асинхронной проверке ссылок: {e}")

    print(f"Все проверки для {target_url} завершены успешно.")


# --- ОТДЕЛЬНЫЕ ТЕСТЫ ДЛЯ ИСТИННОГО ПАРАЛЛЕЛИЗМА (для -n 4) ---

def test_footer_on_homepage(page: Page):
    """Проверка футера на главной странице."""
    run_footer_check(page, "")

def test_footer_on_projects_page(page: Page):
    """Проверка футера на странице проектов."""
    run_footer_check(page, "projects")

def test_footer_on_company_page(page: Page):
    """Проверка футера на странице о компании."""
    run_footer_check(page, "company")