from pywinauto.application import Application
import time

print("1. Starting Notepad...")
# Start Notepad. 'uia' is the modern backend that works best on Windows 10/11
app = Application(backend="uia").start("notepad.exe")

# Give Notepad a second to fully open
time.sleep(1)

print("2. Connecting to the Notepad window...")
# Connect to the main Notepad window. 
# Note: The title might be in a different language depending on your Windows language.
# If "Untitled - Notepad" fails, check the exact title of your window.
notepad_window = app.window(title="Untitled - Notepad")

print("3. Typing text into the editor...")
# Find the text editing area (usually classified as a 'Document' control)
editor = notepad_window.child_window(control_type="Edit")
editor.type_keys("Hello! This is automated text from Python.", with_spaces=True)

print("4. Opening the Save dialog...")
# Use keyboard shortcuts to open the Save dialog (Ctrl + S)
editor.type_keys("^s")  # ^ means Ctrl
time.sleep(1) # Wait for the dialog to appear

print("5. Handling the Save File Dialog...")
# Connect to the Save dialog window
save_dialog = app.window(title="Save As")

# Type the file name
file_name_input = save_dialog.child_window(auto_id="1001", control_type="Edit") # Standard Windows file name input ID
file_name_input.type_keys("automated_test.txt")

# Click the Save button
save_button = save_dialog.child_window(title="Save", control_type="Button")
save_button.click()
time.sleep(1) 

print("6. Handling the 'Confirm Save As' popup (if file exists)...")
try:
    # If the file already exists, Windows shows a confirmation popup
    confirm_dialog = app.window(title="Confirm Save As")
    if confirm_dialog.exists():
        print("   -> File exists, clicking Yes to overwrite...")
        yes_button = confirm_dialog.child_window(title="Yes", control_type="Button")
        yes_button.click()
except Exception:
    pass # If the popup doesn't exist, do nothing

print("✅ Success! File saved automatically.")
time.sleep(1)

print("7. Closing Notepad...")
# Close the window (using the standard Alt+F4 shortcut)
notepad_window.type_keys("%{F4}") # % means Alt