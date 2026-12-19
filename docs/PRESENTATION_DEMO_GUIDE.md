# ORCHESTRA presentation guide

## Windows startup and live procedure

1. Use the configured checkout with backend virtual environment and frontend dependencies installed. Start Ollama. In PowerShell run `ollama list` and confirm `qwen2.5:7b` is installed.
2. Run `Set-Location C:\Users\Asus\Desktop\Projects\ORCHESTRA` then `.\start.cmd`. Keep the server windows open. Open http://localhost:5173 and check backend and model readiness in Settings. If startup fails, see [manual startup](LOCAL_DEMO.md#manual-startup).
3. Open Create Mission, scroll to Demo Library and select **Use example** for the chosen card. Download each sample or use the paths below relative to the checkout. Attach the files through Input files. Selection alone does not upload or run anything.
4. Compare the objective and switches with the recipe. Start mission once. While it runs, explain the steps below. Open View results, read the status and inspect the Evidence Explorer. Expand Technical details to trace inputs and outputs.
5. Preview available charts and PDFs. Download files before restarting the backend. Session history and links expire. If a stage fails, inspect Execution log and outstanding checks. Keep a partial result labelled partial. Retry with a new mission only after checking inputs and local model availability.

## Suggested sequence

Open Agents & Tools. Six roles share one local model with distinct contracts and permissions. The Manager plans, the Researcher extracts, the Executor processes data, the Critic reviews, the Verifier checks and the Reporter writes. Tasks run sequentially as dependencies allow. A mission can use either or both workers. The application authorizes tool calls and publishes files.

Show sales first, then PDF research, then cleaning. Add student performance if time permits. Use the figures below as a separate answer key. Never paste them into an objective. Deterministic checks can recompute numbers and match excerpts even when AI review disagrees. They cannot establish that an interpretation is complete.

Live runs generate new responses with Ollama. Deterministic tests supply controlled decisions and run actual tools. Replay reuses saved responses to inspect behavior without inference. All six recipes have deterministic tests. Only the single-document PDF was run live for this update. It returned partial evidence after Reporter omitted verification limitations. The subsequent omission repair was tested deterministically. Sales and PDF browser checks also used replay. Model planning and review can vary, especially for multiple documents and ordered CSV steps.

## 1. Sales analysis

Compare revenue and rank products. Follow startup steps 1–5 above using [demo/sales_demo.csv](../demo/sales_demo.csv).

> Inspect the supplied sales dataset, calculate total revenue, determine revenue by product and identify the highest-revenue product using actual tool results.

Set PDF on and comparison chart on. Expect a PDF and PNG.

**While running** — The Executor calculates each group. The application can check arithmetic independently of the language model.

**Independent check** — Sum the revenue column across six transactions. Repeat for each product across both months. Laptop earns 250,000, Keyboard 13,500 and Mouse 9,000. The total is 272,500.

**Inspect and recover** — Compare the group table, chart labels and report against the three sums. If only one month appears, check the uploaded file and grouping.

## 2. PDF research

Trace findings to the original pages. Follow startup steps 1–5 above using [demo/research_demo.pdf](../demo/research_demo.pdf).

> Read the supplied PDF, identify the key findings and provide an accurate structured summary with source and page references.

Set PDF on and comparison chart off. Expect a PDF with page references.

**While running** — The Researcher links a quote to an extraction. Matching a page does not establish that a summary covers every relevant point.

**Independent check** — Page 1 records 18 + 24 = 42 Orchid deliveries. Page 2 records 35 + 41 = 76 Cedar deliveries. Both exclude returns.

**Inspect and recover** — Match each cited excerpt to its page and result ID, then open the downloaded PDF. If it says evidence only, present it as a partial result and inspect the failed stage.

## 3. Student performance

Compare subject means and rank students. Follow startup steps 1–5 above using [demo/student_performance.csv](../demo/student_performance.csv).

> Calculate mean marks by subject and separately by student. Identify the highest-ranked student by mean marks. Chart the subject means and generate a PDF report.

Set PDF on and comparison chart on. Expect a PDF and PNG.

**While running** — The same 24 observations answer two questions because we change the grouping key.

**Independent check** — Average eight marks per subject. Math and Science tie at 83, English averages 81.5. Average three marks per student. Chitra leads with 94, followed by Gia 90, Asha and Esha 85, Hari 83, Ben 76, Farid 74 and Dev 73.

**Inspect and recover** — Look for two separate group results. Compare the chart with subject means and the PDF with both rankings. A single combined grouping answers a different question. Restore the exact objective if grouping fails.

## 4. Monthly expenses

Rank April spending categories in INR. Follow startup steps 1–5 above using [demo/monthly_expenses.csv](../demo/monthly_expenses.csv).

> Calculate total amount and amount by category. Identify the highest-spending category and generate a comparison chart and PDF report.

Set PDF on and comparison chart on. Expect a PDF and PNG.

**While running** — The tool adds transactions in one currency. No exchange rate or budget assumption is needed.

**Independent check** — Sum ten April amounts in INR. Housing totals 13,000, Food 4,000, Travel 2,300 and Utilities 2,000. Total spending is 21,300 INR.

**Inspect and recover** — Check category totals against the chart and PDF. If the total differs, check for missing transactions or duplicate uploads.

## 5. Dataset cleaning

Remove duplicate and incomplete contacts. Follow startup steps 1–5 above using [demo/dirty_dataset.csv](../demo/dirty_dataset.csv).

> Inspect the CSV and count missing values. Remove exact duplicates, trim name and city, then drop rows missing email. Export the cleaned CSV and summarize the changes.

Set PDF off and comparison chart off. Expect a cleaned CSV export.

**While running** — The application creates a new dataset. The export step must read that transformed copy.

**Independent check** — Seven rows include two missing emails. Remove one duplicate of ID 2, trim name and city, then remove IDs 3 and 5 for missing email. Four contacts remain in order, 1 Ada Pune, 2 Bo Delhi, 4 Di Kochi and 6 Fay Delhi.

**Inspect and recover** — Download the CSV and open it as text. Verify four data lines, unchanged emails and trimmed fields. Compare the original seven lines with the repository copy. Check the export input points to the cleaned artifact if extra rows appear.

## 6. Project research

Compare requirements with progress across two PDFs. Follow startup steps 1–5 above using [demo/project_requirements.pdf](../demo/project_requirements.pdf) and [demo/project_progress.pdf](../demo/project_progress.pdf).

> Read both PDFs. Compare project requirements with progress. Identify completed and outstanding requirements. Cite each document and page for each finding and generate a consolidated PDF report.

Set PDF on and comparison chart off. Expect a PDF with page references.

**While running** — Matching requirement IDs lets us compare plans with progress. A citation confirms source text. A person still checks the comparison.

**Independent check** — On requirements page 1, R1 specifies catalogue search, R2 an offline checkout queue and R3 a weekly audit export. Progress page 1 says R1 passed acceptance, R2 awaits testing and R3 has not started.

**Inspect and recover** — Find both filenames and separate extraction references. Check each R number across both pages and the consolidated PDF. If a document is missing, reattach both originals in a new mission.

## Reporting verification record

The original session returned HTTP 404 when inspected. Its exact rejected field could not be recovered. Controlled tests reproduced invalid source references, missing required fields and omitted verification limitations. A separate live run used seven generations and three tool runs. The Verifier returned failed and Reporter omitted limitations after correction. Six page findings survived in a downloadable evidence-only PDF. The application now restores omitted restrictions from the verifier for cited research and keeps the report partial. Invalid references still go through bounded correction. A rejected report can only yield an evidence-only PDF when its excerpts can be confirmed against mission extraction results.

For the two-group mean and ordered cleanup workflows, use the exact objective patterns and a single Executor task. Reworded requests may use ordinary planning instead. The multi-document test checks page extraction and source coverage. It cannot guarantee a live model will interpret every requirement correctly.
