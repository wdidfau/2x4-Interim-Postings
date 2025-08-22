import pandas as pd
import os
from Script import main as allocation_main

def run_test():
    print("===== Starting Test Run =====")

    # 1. Create dummy data
    # Preference data
    prefs_data = {
        "Timestamp": ["2023-01-01 10:00:00", "2023-01-01 10:05:00", "2023-01-01 10:10:00"],
        "MCR No": ["MCR123", "MCR456", "MCR789"],
        "Name (as per NRIC)": ["Dr. Alice", "Dr. Bob", "Dr. Charlie"],
        "Completed NS": ["No", "No", "No"],
        "Mandatory Posting for NS Choice #1 (2x4mths)": ["Gen Med", "Paeds", "Ortho"],
        "Mandatory Posting for NS Choice #2 (2x4mths)": ["Paeds", "Gen Med", "Gen Surg"],
        "Mandatory Posting for NS Choice #3 (2x4mths)": ["", "", ""],
        "Mandatory Posting for NS Choice #4 (2x4mths)": ["", "", ""],
        "Mandatory Posting for NS Choice #5 (2x4mths)": ["", "", ""],
        "Elective Posting Choice #1 (2x4mths)": ["Plastics", "Cardio", "Derm"],
        "Elective Posting Choice #2 (2x4mths)": ["Derm", "Plastics", "Cardio"],
        "Elective Posting Choice #3 (2x4mths)": ["", "", ""],
        "Elective Posting Choice #4 (2x4mths)": ["", "", ""],
        "Elective Posting Choice #5 (2x4mths)": ["", "", ""],
    }
    df_prefs = pd.DataFrame(prefs_data)

    # Category data
    cat_data = {
        "Posting": ["Gen Med", "Paeds", "Ortho", "Gen Surg", "Plastics", "Cardio", "Derm"],
        "Category": ["Medicine", "Medicine", "Surgery", "Surgery", "Surgery", "Medicine", "Medicine"],
    }
    df_cat = pd.DataFrame(cat_data)

    # HOD pre-allocation data
    hod_data = {
        "MCR No": ["MCR123"],
        "Posting": ["Gen Med"]
    }
    df_hod = pd.DataFrame(hod_data)

    # 2. Create directories and save Excel files
    output_dir = "test_output"
    data_dir = "test_data"
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)

    prefs_file = os.path.join(data_dir, "prefs.xlsx")
    cat_file = os.path.join(data_dir, "cat.xlsx")
    hod_file = os.path.join(data_dir, "hod.xlsx")

    df_prefs.to_excel(prefs_file, index=False)
    df_cat.to_excel(cat_file, index=False)
    df_hod.to_excel(hod_file, index=False)

    print(f"Dummy data created in '{data_dir}/'")

    # 3. Run the allocation script
    try:
        allocation_main(
            preference_file=prefs_file,
            category_file=cat_file,
            hod_preallocation_file=hod_file,
            output_dir=output_dir
        )
        print("\n===== Test Run Finished Successfully =====")
    except Exception as e:
        print(f"\n===== Test Run FAILED with error: {e} =====")
        raise

if __name__ == "__main__":
    run_test()
