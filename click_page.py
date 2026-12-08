from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

# 1. Initialize the browser (Chrome)
driver = webdriver.Chrome()
driver.maximize_window()

# Set up a wait to handle page loading smoothly
wait = WebDriverWait(driver, 10)

try:
    # 2. Open the main website
    print("Opening the website...")
    driver.get("https://the-internet.herokuapp.com/")
    
    # 3. Find and click the "Form Authentication" link
    print("Looking for 'Form Authentication' link...")
    # We use partial link text because it's a simple text link
    auth_link = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Form Authentication")))
    auth_link.click()
    
    # 4. Wait for the new page to load and find the Username field
    print("Waiting for the login page to load...")
    username_field = wait.until(EC.presence_of_element_located((By.ID, "username")))
    
    # 5. Fill in the credentials
    # (The default valid credentials for this site are tomsmith / SuperSecretPassword!)
    print("Typing username and password...")
    username_field.send_keys("tomsmith")
    
    password_field = driver.find_element(By.ID, "password")
    password_field.send_keys("SuperSecretPassword!")
    
    # 6. Find and click the "Login" button
    print("Clicking login...")
    login_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
    login_button.click()
    
    # 7. Verify if login was successful
    # On this site, a successful login shows a green success banner
    success_banner = wait.until(EC.presence_of_element_located((By.CLASS_NAME, "flash.success")))
    print(f"Success! Message on screen: {success_banner.text}")
    
    # Keep the browser open for a few seconds so you can see the result
    time.sleep(10)
    
except Exception as e:
    print(f"An error occurred: {e}")

finally:
    # 8. Close the browser
    driver.quit()