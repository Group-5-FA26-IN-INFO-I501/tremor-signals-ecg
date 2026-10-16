from tremor.db import fetch_df

def find_patient(conn, subject_id):
    # deliberately bad: SQL built from a string
    return fetch_df(conn, f"SELECT * FROM patients WHERE subject_id = {subject_id}")
