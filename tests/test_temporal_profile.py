"""Deterministic calendar arithmetic, precision and sequence/window scope."""
import unittest
from datetime import date, timedelta

from scripts import temporal_profile as t


def inputs(values):
    return [dict(image_id=f'I{i+1:02d}', capture=dict(value=value,
                 precision={4: 'year', 7: 'month', 10: 'day'}.get(len(value or ''), 'unknown')))
            for i, value in enumerate(values)]


class ProfileTests(unittest.TestCase):
    def profile(self, values):
        return t.build_profile(inputs(values), 'selected_window')

    def test_leap_dates_and_exact_values_have_no_bounds(self):
        p = self.profile(['2024-02-28', '2024-03-01'])
        self.assertEqual(p['duration_days'], 2)
        self.assertEqual(p['adjacent_intervals'][0]['days'], 2)
        self.assertEqual(p['median_gap_days'], 2)
        self.assertNotIn('duration_bounds_days', p)
        self.assertNotIn('bounds_days', p['adjacent_intervals'][0])
        self.assertNotIn('temporal_scale', p)
        self.assertEqual(p['sampling_regularity'], 'insufficient')

    def test_partial_precision_bounds_and_missing_complete_duration(self):
        p = self.profile(['2024-02', '2024-03-01'])
        self.assertIsNone(p['duration_days'])
        self.assertEqual(p['duration_bounds_days'], [1, 29])
        self.assertEqual(p['adjacent_intervals'][0]['bounds_days'], [1, 29])
        self.assertIsNone(p['median_gap_days'])
        self.assertEqual(p['sampling_regularity'], 'uncertain')
        p = self.profile(['2023', '2024'])
        self.assertEqual(p['duration_bounds_days'], [1, 730])
        p = self.profile(['2023', None, '2024-01-01'])
        self.assertIsNone(p['duration_days'])
        self.assertNotIn('duration_bounds_days', p)
        self.assertEqual(p['missing_date_count'], 1)

    def test_zero_negative_and_regularity_precedence(self):
        for days, gap in [(['2024-03-01', '2024-03-01'], 0),
                          (['2024-03-01', '2024-02-28'], -2)]:
            p = self.profile(days)
            self.assertEqual(p['adjacent_intervals'][0]['days'], gap)
            self.assertEqual(p['sampling_regularity'], 'uncertain')
            self.assertIsNone(p['median_gap_days'])
        self.assertEqual(self.profile(['2024-03-01', '2024-02-28'])['order_status'], 'contradictory')

    def test_regularity_boundary_and_irregular_sampling(self):
        for gaps, expected in [([10, 10], 'insufficient'), ([10, 10, 11], 'regular'),
                               ([10, 10, 12], 'irregular'), ([10, 0, 10], 'uncertain')]:
            dates = [date(2024, 1, 1)]
            for gap in gaps: dates.append(dates[-1] + timedelta(days=gap))
            self.assertEqual(self.profile([d.isoformat() for d in dates])['sampling_regularity'], expected)

    def test_full_sequence_and_window_are_distinct_deterministic(self):
        rows = inputs(['2024-03-15', '2024-06-15', '2024-09-15', '2024-12-15'])
        full = t.build_profile(rows, 'full_sequence')
        window = t.build_profile(rows[1:3], 'selected_window')
        self.assertEqual(full['duration_days'], 275)
        self.assertEqual(full['sampling_regularity'], 'regular')
        self.assertEqual(window['observation_count'], 2)
        self.assertEqual(window['image_ids'], ['I02', 'I03'])
        self.assertEqual(window['duration_days'], 92)
        self.assertEqual(full, t.build_profile(rows, 'full_sequence'))

    def test_empty_singleton_qualifiers_unknown_precision_and_invalid(self):
        self.assertIsNone(self.profile([])['duration_days'])
        self.assertEqual(self.profile(['2024-02-29'])['duration_days'], 0)
        self.assertEqual(self.profile(['2024'])['duration_bounds_days'], [0, 0])
        rows = inputs(['1915', '1917'])
        rows[0]['capture']['uncertainty'] = 'Approximate catalogue year.'
        p = t.build_profile(rows, 'selected_window')
        self.assertIn('Approximate catalogue year.', str(p['date_issues']))
        rows[0]['capture']['precision'] = 'unknown'
        self.assertEqual(t.build_profile(rows, 'selected_window')['missing_date_count'], 1)
        with self.assertRaises(ValueError): self.profile(['2023-02-29'])
        with self.assertRaises(ValueError): t.build_profile(rows, 'location')
        with self.assertRaises(ValueError): t.build_profile([rows[0], rows[0]], 'selected_window')


if __name__ == '__main__':
    unittest.main()
