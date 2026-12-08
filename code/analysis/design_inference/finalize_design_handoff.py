"""Create aggregate-only handoff once every planned design sensitivity is complete."""
from pathlib import Path
import json,hashlib
import pandas as pd
OUT=Path(__file__).resolve().parent

def main():
    manifest=json.loads((OUT/'design_inference_manifest.json').read_text())
    assert manifest['all_converged'] and manifest['unique_mean_model_fits']==500
    a=pd.read_csv(OUT/'design_contrasts.csv')
    assert a.rd_m.eq(20).all() and a[['rd_estimate','rd_lower','rd_upper','rr','rr_lower','rr_upper']].notna().all().all()
    assert a.source.nunique()==4 and a.outcome.nunique()==7
    # All three comparisons and endpoints are retained, not just favourable ones.
    compact=a[a.outcome.isin(['overall','dressing'])].copy()
    compact.to_csv(OUT/'design_overall_and_dressing_full_summary.csv',index=False)
    methods=("We examined whether inference depended on correlation within households or source sampling units, without changing the fitted mean models, covariate imputations, response weights or standardization targets. Household linkage was complete for all 19,310 primary participants. Source-specific overall models retained all 12 objective-change/self-rated-health cells, whereas source-specific item models retained their original additive self-rated-health specification; pooled models retained the original full cells. For HRS, 56 Tracker strata and 112 sampling-error computation units were represented in every analysed outcome. We aggregated outcome scores within these units and centered their sums within strata, applying m_h/(m_h-1) within each stratum. Household and CHARLS community sensitivities used cluster score covariance with CR1 correction G/(G-1)*(n-1)/(n-k), where k was the full multinomial score-vector dimension. Twenty-imputation estimates were combined using Rubin variance and Barnard–Rubin degrees of freedom, with complete-data degrees of freedom G-1 for unstratified clusters and G-H for the HRS stratified analysis. ELSA supplied verified wave-4 household identifiers but no usable HSE cluster identifiers. No national sampling weights were introduced. These covariance analyses condition on fitted response weights and empirical targets; the separate person bootstrap evaluates refitting uncertainty and is not a survey-design bootstrap.")
    (OUT/'DESIGN_METHODS_EN.txt').write_text(methods+'\n',encoding='utf-8')
    lines=[f"All {manifest['unique_mean_model_fits']} retained mean-model fits converged; {manifest['fallback_mean_models']} required the predeclared stronger penalty. The maximal difference from frozen individual-sandwich risk differences was {manifest['original_result_max_errors']['point_error']:.3g}. Cluster covariance changes inference, not point estimates.",
           'The following intervals are pointwise and retain the original primary/secondary/exploratory hierarchy.']
    priority=[('Pooled','overall','P1_grip_vs_weight','adl'),('Pooled','overall','P1_grip_vs_weight','death'),
              ('Pooled','overall','P1_grip_vs_weight','adverse'),('Pooled','overall','P2_dual_vs_weight','adverse'),
              ('Pooled','overall','P3_good_dual_vs_stable','adverse'),('Pooled','dressing','P1_grip_vs_weight','adl'),
              ('HRS','overall','P1_grip_vs_weight','adl'),('HRS','overall','P1_grip_vs_weight','death'),
              ('HRS','overall','P3_good_dual_vs_stable','adverse'),('HRS','dressing','P1_grip_vs_weight','adl')]
    for source,outcome,contrast,endpoint in priority:
        z=a[a.source.eq(source)&a.outcome.eq(outcome)&a.contrast.eq(contrast)&a.endpoint.eq(endpoint)]
        for r in z.itertuples():
            lines.append(f"{source}; {outcome}; {contrast}; {endpoint}; {r.variance_method}: RD {100*r.rd_estimate:.2f} percentage points (95% CI {100*r.rd_lower:.2f} to {100*r.rd_upper:.2f}); SE ratio versus person covariance {r.se_ratio_vs_person:.3f}; inference df {r.rd_df:.1f}.")
    (OUT/'DESIGN_RESULTS_FACTS_EN.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    names=['design_contrasts.csv','design_overall_and_dressing_full_summary.csv','original_result_reproduction.csv',
           'design_linkage_counts.csv','outcome_cluster_support.csv','design_linkage_audit.json','design_model_diagnostics.json',
           'design_inference_manifest.json','covariance_primitive_validation.json','DESIGN_METHODS_EN.txt','DESIGN_RESULTS_FACTS_EN.txt',
           'audit_design_linkage.py','run_design_covariance.py','finalize_design_handoff.py']
    allow={'scope':'Aggregate results and code only; private/ and individual linkage parquet excluded',
           'files':[{'path':name,'sha256':hashlib.sha256((OUT/name).read_bytes()).hexdigest()} for name in names]}
    (OUT/'release_allowlist.json').write_text(json.dumps(allow,indent=2),encoding='utf-8')
    print('\n'.join(lines))

if __name__=='__main__':main()
