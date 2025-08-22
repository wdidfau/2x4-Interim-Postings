import os
import pandas as pd
import pulp
import re

############################################
# HELPER FUNCTIONS
############################################

def remove_extra_spaces(text):
    """
    Replace any sequence of one or more whitespace characters
    with a single space, and also strip leading/trailing spaces.
    """
    return re.sub(r"\s+", " ", text.strip())

def load_preference_data(path):
    """
    Loads the MO preference data from 'path' (Excel) and
    filters only MOs with Completed NS == 'No'.
    Returns the filtered DataFrame.
    """
    df = pd.read_excel(path)
    df_filtered = df[df["Completed NS"] == "No"].copy()
    df_filtered.reset_index(drop=True, inplace=True)

    # Drop duplicate entries and keep the latest form submission per MO
    df_filtered["Timestamp"] = pd.to_datetime(df_filtered["Timestamp"], errors="coerce")
    df_filtered.sort_values(by=["MCR No", "Timestamp"], ascending=[True, False], inplace=True)
    df_filtered.drop_duplicates(subset=["MCR No"], keep="first", inplace=True)

    return df_filtered

def load_posting_category_data(path):
    """
    Loads the posting-category mapping data from 'path' (Excel).
    """
    df_cat = pd.read_excel(path)
    return df_cat


def load_hod_preallocation_data(path):
    """
    Loads the HOD pre-allocation data from 'path' (Excel).
    The Excel file should contain 'MCR No' and 'Posting' columns.
    Returns a dictionary mapping MCR No to Posting.
    """
    if not path or not os.path.exists(path):
        return {}  # Return an empty dict if no file is provided or found

    df_hod = pd.read_excel(path)

    # Basic validation
    if "MCR No" not in df_hod.columns or "Posting" not in df_hod.columns:
        raise ValueError("HOD pre-allocation file must contain 'MCR No' and 'Posting' columns.")

    # Remove rows where MCR No or Posting is missing
    df_hod.dropna(subset=["MCR No", "Posting"], inplace=True)

    # Clean up data
    df_hod["MCR No"] = df_hod["MCR No"].apply(
        lambda x: remove_extra_spaces(str(x)) if pd.notnull(x) else x
    )
    df_hod["Posting"] = df_hod["Posting"].apply(
        lambda x: remove_extra_spaces(str(x)) if pd.notnull(x) else x
    )

    # Create the dictionary {MCR No: Posting}
    # If there are duplicate MCRs, the last one in the file will be kept.
    preallocation_dict = pd.Series(df_hod.Posting.values, index=df_hod["MCR No"]).to_dict()

    return preallocation_dict


def make_score(rank, top_score=5, decrement=1):
    """
  Scoring logic: #1 choice = 5 points, #2 = 4, and so forth. Else, 0 points
    """
    if 1 <= rank <= 5:
        return top_score - (rank - 1) * decrement
    else:
        return 0

def build_score_dicts_posting_level(df, hod_preallocation_data=None):
    """
    Build mandatory_score and elective_score dictionaries at the
    specific POSTING level, based on each MO's top 5 preferences.

    Also incorporates HOD pre-allocations, giving them a fixed score of 5.
    """
    # Column sets for top 5
    mand_cols = [
        "Mandatory Posting for NS Choice #1 (2x4mths)",
        "Mandatory Posting for NS Choice #2 (2x4mths)",
        "Mandatory Posting for NS Choice #3 (2x4mths)",
        "Mandatory Posting for NS Choice #4 (2x4mths)",
        "Mandatory Posting for NS Choice #5 (2x4mths)",
    ]
    elect_cols = [
        "Elective Posting Choice #1 (2x4mths)",
        "Elective Posting Choice #2 (2x4mths)",
        "Elective Posting Choice #3 (2x4mths)",
        "Elective Posting Choice #4 (2x4mths)",
        "Elective Posting Choice #5 (2x4mths)",
    ]

    # Collect all possible postings
    all_mand = set()
    for col in mand_cols:
        all_mand.update(df[col].dropna().tolist())
    all_elect = set()
    for col in elect_cols:
        all_elect.update(df[col].dropna().tolist())

    all_mand = sorted(list(all_mand))
    all_elect = sorted(list(all_elect))

    # Build dictionaries
    mandatory_score = {}
    elective_score = {}

    for mo_idx, row in df.iterrows():
        # For each mo, build a map from posting => score
        # using rank-based scoring
        mo_mand_map = {}
        for rank, col in enumerate(mand_cols, start=1):
            posting = row[col]
            if pd.notnull(posting):
                mo_mand_map[posting] = make_score(rank, top_score=5, decrement=1)
        mo_elect_map = {}
        for rank, col in enumerate(elect_cols, start=1):
            posting = row[col]
            if pd.notnull(posting):
                mo_elect_map[posting] = make_score(rank, top_score=5, decrement=1)

        # Fill in the final dictionaries
        for mp in all_mand:
            val = mo_mand_map.get(mp, 0)
            mandatory_score[(mo_idx, mp)] = val
        for ep in all_elect:
            val = mo_elect_map.get(ep, 0)
            elective_score[(mo_idx, ep)] = val

    # Apply HOD pre-allocations, overriding previous scores
    if hod_preallocation_data:
        # Create a reverse map from MCR No to mo_idx for quick lookup
        mcr_to_mo_idx = pd.Series(df.index, index=df["MCR No"]).to_dict()

        for mcr_no, posting in hod_preallocation_data.items():
            mo_idx = mcr_to_mo_idx.get(mcr_no)

            if mo_idx is not None:
                # Check if the posting is in mandatory or elective lists and assign score
                if posting in all_mand:
                    mandatory_score[(mo_idx, posting)] = 5
                    print(
                        f"[INFO] Pre-allocated score of 5 assigned to MO {mcr_no} for mandatory posting: {posting}"
                    )
                elif posting in all_elect:
                    elective_score[(mo_idx, posting)] = 5
                    print(
                        f"[INFO] Pre-allocated score of 5 assigned to MO {mcr_no} for elective posting: {posting}"
                    )
                else:
                    print(
                        f"[WARNING] Pre-allocated posting '{posting}' for MCR No '{mcr_no}' not found in any posting list."
                    )

    return all_mand, all_elect, mandatory_score, elective_score

def build_score_dicts_category_level(df, df_cat):
    """
    Build mandatory_score and elective_score dictionaries at the
    CATEGORY level, based on each MO's top 5 category preferences.

    Category scores are 0.5 less than posting scores
    """
    # 1) Build a dictionary for postings => category
    posting_to_cat = {}
    for _, r in df_cat.iterrows():
        post = r["Posting"]
        cat = r["Category"]
        posting_to_cat[post] = cat

    # Column sets for top 5
    mand_cols = [
        "Mandatory Posting for NS Choice #1 (2x4mths)",
        "Mandatory Posting for NS Choice #2 (2x4mths)",
        "Mandatory Posting for NS Choice #3 (2x4mths)",
        "Mandatory Posting for NS Choice #4 (2x4mths)",
        "Mandatory Posting for NS Choice #5 (2x4mths)"
    ]
    elect_cols = [
        "Elective Posting Choice #1 (2x4mths)",
        "Elective Posting Choice #2 (2x4mths)",
        "Elective Posting Choice #3 (2x4mths)",
        "Elective Posting Choice #4 (2x4mths)",
        "Elective Posting Choice #5 (2x4mths)"
    ]

    # For each MO, we find up to 5 categories for Mandatory, 5 for Elective

    def category_score(rank):
        if 1 <= rank <= 5:
            return 5.5 - rank  # Correctly maps rank 1 → 4.5, rank 2 → 3.5, ..., rank 5 → 0.5
        return 0  # If rank is outside top 5, return 0

    # Build the set of ALL categories that appear in df_cat
    all_categories = sorted(set(df_cat["Category"].tolist()))

    # Build dictionaries
    mandatory_score = {}
    elective_score = {}

    # Tracks postings that are not reflected in Posting Dictionary
    missing_postings = []

    for mo_idx, row in df.iterrows():
        # Build MO's top-5 categories for Mandatory
        mo_mand_cat_map = {}
        for rank, col in enumerate(mand_cols, start=1):
            posting = row[col]
            if pd.notnull(posting):
                cat = posting_to_cat.get(posting, None)
                if cat is not None:
                    # If MO already has that category with a better rank, keep that
                    current_score = category_score(rank)
                    if cat not in mo_mand_cat_map:
                        mo_mand_cat_map[cat] = category_score(rank)
                    else:
                        # If the same category appears multiple times,
                        # keep the maximum (i.e. higher score from a better rank).
                        mo_mand_cat_map[cat] = max(mo_mand_cat_map[cat], current_score)
                else:
                    # Append missing postings to exceptions df
                    missing_postings.append(posting)

        # Build MO's top-5 categories for Elective
        mo_elect_cat_map = {}
        for rank, col in enumerate(elect_cols, start=1):
            posting = row[col]
            if pd.notnull(posting):
                cat = posting_to_cat.get(posting, None)
                if cat is not None:
                    current_score = category_score(rank)
                    if cat not in mo_elect_cat_map:
                        mo_elect_cat_map[cat] = category_score(rank)
                    else:
                        mo_elect_cat_map[cat] = max(mo_elect_cat_map[cat], current_score)
                else:
                    missing_postings.append(posting)

        # Fill dictionaries for categories
        for cat in all_categories:
            mandatory_score[(mo_idx, cat)] = mo_mand_cat_map.get(cat, 0)
            elective_score[(mo_idx, cat)] = mo_elect_cat_map.get(cat, 0)

    # If any postings were not found in the dictionary, raise an error now
    if missing_postings:
        # Convert to set to remove duplicates, then back to list for printing
        missing_postings = list(set(missing_postings))
        error_msg = (
            "Error: The following postings were not found in the dictionary:\n"
            + "\n".join(str(p) for p in missing_postings)
        )
        raise ValueError(error_msg)

    return all_categories, mandatory_score, elective_score

############################################
# ILP SOLVER (COMMON LOGIC)
############################################

def solve_allocation_ilp(df,
                         mandatory_items,
                         elective_items,
                         mandatory_score,
                         elective_score,
                         min_score=5,
                         level="Posting",
                         hod_preallocation_data=None):
    """
    ILP Solver with **1% Optimality Gap** to return an allocation
    once the best integer solution is within 1% of the best possible solution.

    Parameters:
    - df: DataFrame with filtered MOs (Completed NS == "No").
    - mandatory_items: List of all Mandatory postings or categories.
    - elective_items: List of all Elective postings or categories.
    - mandatory_score: Dict mapping (mo, item) -> score.
    - elective_score: Dict mapping (mo, item) -> score.
    - min_score: Minimum total score per MO.
    - level: "Posting" or "Category" (for logging purposes).

    Returns:
    - allocation dictionary (if feasible) OR None (if infeasible).
    """

    mos = df.index.tolist()
    blocks = [1, 2]

    print(f"\n[INFO] Running ILP Model for {level}-Level Allocation")
    print(f" - MOs to allocate: {len(mos)}")
    print(f" - Mandatory {level}s: {len(mandatory_items)}")
    print(f" - Elective {level}s: {len(elective_items)}")
    print(f" - Minimum score per MO: {min_score}")
    print(" - Setting up decision variables, constraints, and objective function...")

    # Create the model
    model = pulp.LpProblem(f"MO_Allocation_{level}", pulp.LpMaximize)

    # Decision Variables
    X = {}  # Mandatory assignments
    Y = {}  # Elective assignments

    for mo in mos:
        for m in mandatory_items:
            for b in blocks:
                X[(mo, m, b)] = pulp.LpVariable(f"X_{mo}_{m}_{b}", cat=pulp.LpBinary)
        for e in elective_items:
            for b in blocks:
                Y[(mo, e, b)] = pulp.LpVariable(f"Y_{mo}_{e}_{b}", cat=pulp.LpBinary)

    print(" - Decision variables created.")

    # Constraints

    # 1) Each MO must have **1 Mandatory + 1 Elective**
    for mo in mos:
        model += (pulp.lpSum(X[(mo, m, b)] for m in mandatory_items for b in blocks) == 1), f"OneMandatory_{mo}"
        model += (pulp.lpSum(Y[(mo, e, b)] for e in elective_items for b in blocks) == 1), f"OneElective_{mo}"

    # 2) Each MO must occupy **exactly one block** with Mandatory and the other block with Elective
    for mo in mos:
        model += (
            pulp.lpSum(X[(mo, m, 1)] for m in mandatory_items) +
            pulp.lpSum(Y[(mo, e, 1)] for e in elective_items) == 1
        ), f"Block1_Assignment_{mo}"

        model += (
            pulp.lpSum(X[(mo, m, 2)] for m in mandatory_items) +
            pulp.lpSum(Y[(mo, e, 2)] for e in elective_items) == 1
        ), f"Block2_Assignment_{mo}"

    print(" - Individual MO constraints added.")

    # 3) Block balancing: **The number of MOs assigned to each posting/category in Block 1 must match Block 2**
    for m in mandatory_items:
        model += (
            pulp.lpSum(X[(mo, m, 1)] for mo in mos) == pulp.lpSum(X[(mo, m, 2)] for mo in mos)
        ), f"BalanceMandatory_{m}"

    for e in elective_items:
        model += (
            pulp.lpSum(Y[(mo, e, 1)] for mo in mos) == pulp.lpSum(Y[(mo, e, 2)] for mo in mos)
        ), f"BalanceElective_{e}"

    print(" - Block balancing constraints added.")

    # 4) HOD pre-allocation constraints
    if hod_preallocation_data and level == "Posting":
        mcr_to_mo_idx = pd.Series(df.index, index=df["MCR No"]).to_dict()

        for mcr_no, posting in hod_preallocation_data.items():
            mo_idx = mcr_to_mo_idx.get(mcr_no)

            if mo_idx is not None:
                # This MO must be assigned to this posting.
                # The posting can be either Mandatory or Elective.

                mand_vars = [X[(mo_idx, posting, b)] for b in blocks if (mo_idx, posting, b) in X]
                elect_vars = [Y[(mo_idx, posting, b)] for b in blocks if (mo_idx, posting, b) in Y]

                if mand_vars or elect_vars:
                    # Sum of assignments for this MO to this posting (across both blocks and types) must be 1
                    model += (
                        pulp.lpSum(mand_vars) + pulp.lpSum(elect_vars) == 1
                    ), f"HOD_Preallocation_{mo_idx}_{posting.replace(' ', '_')}"

                    print(f"[INFO] Added HOD pre-allocation constraint for MO {mcr_no} to posting {posting}.")
                else:
                    # This case should ideally not be hit if the scoring logic already warned about it
                    print(f"[WARNING] HOD pre-allocated posting '{posting}' for MCR '{mcr_no}' not in any item list for ILP constraints.")

        print(" - HOD pre-allocation constraints added.")

    # 5) Minimum score enforcement
    ScoreMO = {}
    for mo in mos:
        ScoreMO[mo] = pulp.LpVariable(f"Score_{mo}", lowBound=0, cat=pulp.LpContinuous)

        model += (
            ScoreMO[mo] ==
            pulp.lpSum([mandatory_score[(mo, m)] * X[(mo, m, b)]
                        for m in mandatory_items for b in blocks]) +
            pulp.lpSum([elective_score[(mo, e)] * Y[(mo, e, b)]
                        for e in elective_items for b in blocks])
        ), f"DefineScoreMO_{mo}"

        model += (ScoreMO[mo] >= min_score), f"MinScoreMO_{mo}"

    print(" - Score constraints added.")

    # Objective: **Maximize sum of all MO scores**
    model.setObjective(pulp.lpSum(ScoreMO[mo] for mo in mos))

    print("\n[INFO] ILP Model Setup Complete. Solving the model now...\n")

    # Solve the ILP with **1% optimality gap**
    result = model.solve(pulp.PULP_CBC_CMD(msg=1, options=["ratioGap 0.01"]))
    status = pulp.LpStatus[result]

    print("\n[INFO] Solver Finished. Status:", status)

    if status == "Optimal":
        print("✅ Optimal solution found!")
    elif status == "Integer Feasible":
        print("✅ Solution found within 1% of optimal!")
    elif status == "Infeasible":
        print("❌ No feasible solution.")
    elif status == "Unbounded":
        print("⚠️ Model is unbounded. Check constraints.")
    else:
        print("⚠️ Solver returned an unknown status:", status)

    if status not in ["Optimal", "Integer Feasible"]:
        return None

    print("\n[INFO] Extracting solution...")

    # Extract solution
    allocation = {
        "Block1_Mand": {},
        "Block1_Elect": {},
        "Block2_Mand": {},
        "Block2_Elect": {},
        "MandatoryScore":{},
        "ElectiveScore": {}
    }
    for mo in mos:
        # Find the assigned mandatory item in each block
        for m in mandatory_items:
            if pulp.value(X[(mo, m, 1)]) == 1:
                allocation["Block1_Mand"][mo] = m
            if pulp.value(X[(mo, m, 2)]) == 1:
                allocation["Block2_Mand"][mo] = m
        # Find the assigned elective item in each block
        for e in elective_items:
            if pulp.value(Y[(mo, e, 1)]) == 1:
                allocation["Block1_Elect"][mo] = e
            if pulp.value(Y[(mo, e, 2)]) == 1:
                allocation["Block2_Elect"][mo] = e

    # Compute each MO's mandatory‐posting score and elective‐posting score
    for mo in mos:
        # sum of mandatory scores across both blocks
        mand_score_sum = sum(
            mandatory_score[(mo, m)] * pulp.value(X[(mo, m, b)])
            for m in mandatory_items for b in blocks
        )
        # sum of elective scores across both blocks
        elect_score_sum = sum(
            elective_score[(mo, e)] * pulp.value(Y[(mo, e, b)])
            for e in elective_items for b in blocks
        )

        allocation["MandatoryScore"][mo] = mand_score_sum
        allocation["ElectiveScore"][mo] = elect_score_sum

    print("[INFO] Allocation complete.")
    return allocation


def build_result_df(df, allocation, level="Posting"):
    """
    Create a DataFrame with columns:
      'Name (as per NRIC)', 'MCR No', 'Block 1', 'Block 2', 'Mandatory Score', 'Elective Score'
    """
    results = []
    for mo in df.index:
        name = df.loc[mo, "Name (as per NRIC)"]
        mcr = df.loc[mo, "MCR No"]

        block1_mand = allocation["Block1_Mand"].get(mo)
        block1_elec = allocation["Block1_Elect"].get(mo)
        block2_mand = allocation["Block2_Mand"].get(mo)
        block2_elec = allocation["Block2_Elect"].get(mo)

        # By constraints, exactly one of these is non-null in each block.
        block1_item = block1_mand if block1_mand is not None else block1_elec
        block2_item = block2_mand if block2_mand is not None else block2_elec

        mo_mand_score = allocation["MandatoryScore"].get(mo, 0)
        mo_elec_score = allocation["ElectiveScore"].get(mo, 0)

        results.append({
            "Name (as per NRIC)": name,
            "MCR No": mcr,
            f"Block 1 {level}": block1_item,
            f"Block 2 {level}": block2_item,
            "Mandatory Score": mo_mand_score,
            "Elective Score": mo_elec_score
        })
    return pd.DataFrame(results)


############################################
# MAIN FLOW
############################################

def main(
        preference_file=None,
        category_file=None,
        output_dir=None,
        hod_preallocation_file=None
):
    # 1) Load all data
    df_prefs = load_preference_data(preference_file)

    if df_prefs.empty:
        print("No MOs found with Completed NS == 'No'. Nothing to allocate.")
        return

    df_prefs = df_prefs.applymap(
        lambda x: remove_extra_spaces(x) if isinstance(x, str) else x
    )

    hod_data = load_hod_preallocation_data(hod_preallocation_file)
    if hod_data:
        print(f"[INFO] Loaded {len(hod_data)} HOD pre-allocations.")

    # 2) FIRST PASS: Try allocation at actual posting level
    print("===== FIRST PASS: Attempting Detailed Posting Allocation =====")

    # Build the score dicts for postings
    mand_posts, elect_posts, mand_score, elect_score = build_score_dicts_posting_level(df_prefs, hod_data)

    allocation_posting = solve_allocation_ilp(
        df=df_prefs,
        mandatory_items=mand_posts,
        elective_items=elect_posts,
        mandatory_score=mand_score,
        elective_score=elect_score,
        min_score=5,
        level="Posting",
        hod_preallocation_data=hod_data
    )

    if allocation_posting is not None:
        print("Success! Found a feasible/optimal solution with actual postings.")
        res_df = build_result_df(df_prefs, allocation_posting, level="Posting")
        print(res_df.head(10))
        out_path_1 = os.path.join(output_dir, "Allocated_MO_Postings_FirstPass.xlsx")
        res_df.to_excel(out_path_1, index=False)
        return
    else:
        print("First pass (posting-level) infeasible. Proceeding to second pass...")

    # 3) SECOND PASS: Allocate by Category
    print("===== SECOND PASS: Attempting Category-Level Allocation =====")

    df_cat = load_posting_category_data(category_file)

    # Build the score dicts for categories
    all_cats, mand_cat_score, elect_cat_score = build_score_dicts_category_level(df_prefs, df_cat)

    allocation_category = solve_allocation_ilp(
        df=df_prefs,
        mandatory_items=all_cats,
        elective_items=all_cats,
        mandatory_score=mand_cat_score,
        elective_score=elect_cat_score,
        min_score=5
    )

    if allocation_category is not None:
        print("Success! Found a feasible/optimal solution with categories.")
        cat_res_df = build_result_df(df_prefs, allocation_category, level="Category")
        print(cat_res_df.head(10))
        out_path_2 = os.path.join(output_dir, "Allocated_MO_Categories_SecondPass.xlsx")
        cat_res_df.to_excel(out_path_2, index=False)
    else:
        print("Second pass (category-level) is also infeasible. No valid solution found.")


if __name__ == "__main__":
    main()
