$ErrorActionPreference = "Continue"

$datasets = @(
"adj_3D_Job_20251219_0826_Track02_Scanner1_8",
"corr_Job_20260303_0808_Track11_Scanner1_20",
"corr_Job_20260303_0808_Track11_Scanner1_22",
"corr_Job_20260303_0808_Track11_Scanner1_24",
"corr_Job_20260303_0808_Track11_Scanner1_25",
"corr_Job_20260303_0808_Track11_Scanner2_21",
"corr_Job_20260303_0808_Track11_Scanner2_24",
"corr_Job_20260303_0808_Track11_Scanner2_27",
"corr_Job_20260303_0808_Track12_Scanner1_3"
)

$ok = 0
$fail = 0

foreach ($id in $datasets) {

    Write-Host ""
    Write-Host "==================================================" -ForegroundColor DarkGray
    Write-Host "BUILDING: $id" -ForegroundColor Yellow
    Write-Host "==================================================" -ForegroundColor DarkGray

    python .\build_dataset_nearest_sample.py $id

    if ($LASTEXITCODE -eq 0) {
        $ok++
        Write-Host "SUCCESS: $id" -ForegroundColor Green
    }
    else {
        $fail++
        Write-Host "FAILED : $id" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "================ FINAL =================" -ForegroundColor Cyan
Write-Host "SUCCESS : $ok" -ForegroundColor Green
Write-Host "FAILED  : $fail" -ForegroundColor Red
Write-Host "========================================" -ForegroundColor Cyan
