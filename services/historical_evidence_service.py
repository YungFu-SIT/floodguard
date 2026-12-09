from incident_matching import IncidentMatcher


class HistoricalEvidenceService:
    """Read-only comparison of official reports, rainfall and drainage works."""

    def __init__(self, historical_data_manager):
        self.historical_data_manager = historical_data_manager

    def assess(self, location, as_of, current_rainfall=None, visible_flood=False):
        historical_manager = self.historical_data_manager
        reports = sorted(IncidentMatcher.matching_reports(location, historical_manager.records('PUB', as_of)), key=lambda report: report['timestamp'], reverse=True)
        works = historical_manager.drainage_works(location.id, as_of)
        latest_work = works[0] if works else None
        # A regional project is not proof that the camera's exact catchment is protected.
        verified_work = next((work for work in works if work['site_scope_verified']), None)
        before_reports, after_reports = [], []
        if verified_work:
            completion = verified_work['completed_at']
            before_reports = [report for report in reports if report['timestamp'] < completion]
            after_reports = [report for report in reports if report['timestamp'] >= completion]
        latest_report = reports[0] if reports else None
        historical_rainfall = None
        if latest_report:
            try:
                historical_rainfall = historical_manager.rainfall_window(location, latest_report['timestamp'])
            except ValueError:
                pass
        if verified_work and after_reports:
            outlook = 'Residual flood risk: matching reports exist after completed works.'
        elif verified_work and before_reports:
            outlook = 'Risk needs reassessment: older reports predate completed works; post-upgrade evidence is insufficient.'
        elif verified_work:
            outlook = 'Completed works verified; historical flood evidence is insufficient to estimate residual risk.'
        elif latest_work:
            outlook = 'Area upgrade documented; exact camera catchment applicability is unverified. Do not discount flood risk.'
        elif reports:
            outlook = 'Possible recurring flooding: past reports found; no applicable completed works verified in imported records.'
        else:
            outlook = 'Insufficient historical evidence. Missing reports or works do not establish safety.'
        comparison = 'Historical rainfall comparison unavailable.'
        if historical_rainfall and current_rainfall is not None:
            previous_rainfall = historical_rainfall['rain30']
            comparison = ('Current 30-minute rainfall is at or above' if current_rainfall >= previous_rainfall else 'Current 30-minute rainfall is below') + ' the rainfall before the latest matching report. This is not a flood threshold.'
        if visible_flood:
            recommendation = 'Review current camera evidence urgently; historical works do not override visible flooding.'
        elif historical_rainfall and current_rainfall is not None and current_rainfall >= historical_rainfall['rain30'] and historical_rainfall['rain30'] > 0 and (not verified_work or after_reports):
            recommendation = 'Heightened monitoring advised: current rainfall resembles a previous reported flood. No public warning without verification.'
        else:
            recommendation = 'Continue monitoring and use the historical context to assess possible risk; history alone cannot confirm a flood.'
        return {'report_count': len(reports), 'latest_report_at': latest_report['timestamp'] if latest_report else None,
                'latest_report_id': latest_report['id'] if latest_report else None,
                'rainfall': historical_rainfall, 'works': latest_work, 'applicable_work': verified_work,
                'before_count': len(before_reports) if verified_work else None,
                'after_count': len(after_reports) if verified_work else None,
                'outlook': outlook, 'comparison': comparison, 'recommendation': recommendation,
                'coverage_note': 'Imported matching alert records, not a complete archive or unique flood count. Area-name matching is approximate. Current weather and CCTV are simulated.'}
