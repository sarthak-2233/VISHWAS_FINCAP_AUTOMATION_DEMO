from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

try:
    print("1. Starting the automated login process...")
    
    # Move browser startup INSIDE the try block
    driver = webdriver.Chrome() 
    print("2. Browser opened successfully.")

    # 2. Go to the login page
    driver.get("https://the-internet.herokuapp.com/login")
    print("3. Navigated to the login page.")

    # 3. Find the username field and type the ID
    # Using WebDriverWait to ensure the field is ready before typing
    username_field = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "username"))
    )
    username_field.send_keys("tomsmith")
    print("4. Typed username.")

    # 4. Find the password field and type the password
    password_field = driver.find_element(By.ID, "password")
    password_field.send_keys("SuperSecretPassword!")
    print("5. Typed password.")

    # 5. Click the login button
    login_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
    login_button.click()
    print("6. Clicked login.")

    # 6. Wait for the success message to appear
    print("7. Waiting for success message...")
    success_message = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, ".flash.success"))
    )
    print("8. Success message found!")

    if "You logged into a secure area!" in success_message.text:
        print("✅ Login Successful!")
    else:
        print("❌ Login failed.")

    input("Press Enter to close the browser...")

except Exception as e:
    # This will print out the exact error if something goes wrong
    print("\n❌ AN ERROR OCCURRED:")
    print(e)

finally:
    # Only quit if the driver was actually created
    if 'driver' in locals():
        driver.quit()