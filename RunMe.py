import tkinter as tk
from tkinter import filedialog
import os

# Import your main() from Script.py. Ensure Script.py is in the same folder or on PYTHONPATH.
from Script import main as allocation_main

def pick_preference_file():
    file_path = filedialog.askopenfilename(
        title="Select Preference Data File",
        filetypes=[("Excel files", "*.xlsx *.xls")]
    )
    if file_path:
        preference_var.set(file_path)

def pick_dictionary_file():
    file_path = filedialog.askopenfilename(
        title="Select Posting Dictionary File",
        filetypes=[("Excel files", "*.xlsx *.xls")]
    )
    if file_path:
        dictionary_var.set(file_path)

def pick_hod_file():
    file_path = filedialog.askopenfilename(
        title="Select HOD Pre-allocation File (Optional)",
        filetypes=[("Excel files", "*.xlsx *.xls")]
    )
    if file_path:
        hod_var.set(file_path)

def pick_output_folder():
    folder_path = filedialog.askdirectory(
        title="Select Output Folder"
    )
    if folder_path:
        output_dir_var.set(folder_path)

def run_allocation():
    """
    Call the main function in Script.py with the
    chosen preference file, dictionary file, and output directory.
    """
    preference_file = preference_var.get()
    dictionary_file = dictionary_var.get()
    hod_file = hod_var.get()
    output_folder = output_dir_var.get()

    if not os.path.isfile(preference_file):
        status_label.config(text="Error: Invalid preference file.", fg="red")
        return
    if not os.path.isfile(dictionary_file):
        status_label.config(text="Error: Invalid dictionary file.", fg="red")
        return
    # HOD file is optional, so we only check it if a path is given
    if hod_file and not os.path.isfile(hod_file):
        status_label.config(text="Error: Invalid HOD pre-allocation file.", fg="red")
        return
    if not os.path.isdir(output_folder):
        status_label.config(text="Error: Invalid output folder.", fg="red")
        return

    # Run the main function from Script.py
    try:
        allocation_main(
            preference_file=preference_file,
            category_file=dictionary_file,
            hod_preallocation_file=hod_file,
            output_dir=output_folder
        )
        status_label.config(text="Allocation complete!", fg="green")
    except Exception as e:
        status_label.config(text=f"Error: {str(e)}", fg="red")

# ---------------------------
# Build the Tkinter UI
# ---------------------------
root = tk.Tk()
root.title("Allocation Tool")

# Use StringVar to store user selections
preference_var = tk.StringVar()
dictionary_var = tk.StringVar()
hod_var = tk.StringVar()
output_dir_var = tk.StringVar()

# Row 1: Preference file
tk.Label(root, text="Preference Data File:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
tk.Entry(root, textvariable=preference_var, width=50).grid(row=0, column=1, padx=5, pady=5)
tk.Button(root, text="Browse...", command=pick_preference_file).grid(row=0, column=2, padx=5, pady=5)

# Row 2: Posting Dictionary
tk.Label(root, text="Posting Dictionary File:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
tk.Entry(root, textvariable=dictionary_var, width=50).grid(row=1, column=1, padx=5, pady=5)
tk.Button(root, text="Browse...", command=pick_dictionary_file).grid(row=1, column=2, padx=5, pady=5)

# Row 3: HOD Pre-allocation File (Optional)
tk.Label(root, text="HOD Pre-allocation File:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
tk.Entry(root, textvariable=hod_var, width=50).grid(row=2, column=1, padx=5, pady=5)
tk.Button(root, text="Browse...", command=pick_hod_file).grid(row=2, column=2, padx=5, pady=5)

# Row 4: Output folder
tk.Label(root, text="Output Folder:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
tk.Entry(root, textvariable=output_dir_var, width=50).grid(row=3, column=1, padx=5, pady=5)
tk.Button(root, text="Browse...", command=pick_output_folder).grid(row=3, column=2, padx=5, pady=5)

# Row 5: Run button
run_button = tk.Button(root, text="Run Allocation", command=run_allocation)
run_button.grid(row=4, column=0, columnspan=3, padx=5, pady=10)

# Row 6: Status label
status_label = tk.Label(root, text="", fg="blue")
status_label.grid(row=5, column=0, columnspan=3, padx=5, pady=5)

root.mainloop()
