"""Verify the frozen handoff and run the poster measurements offline."""
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from posters import poster_features
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from link_films import openings

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'inputs'
OUT = ROOT / 'image_audit'
OUT.mkdir(exist_ok=True)
KEY = 'imdb_id'
FEATURES = ['detail_concentration', 'detail_spatial_compactness',
            'face_area_gap', 'face_surround_detail_contrast']


def read(name):
    return pd.read_csv(INPUT / (name + '.csv'))


def rebuild():
    frame = read('film_sample_final').set_index(KEY, verify_integrity=True).sort_index()
    original = read('film_sample').set_index(KEY, verify_integrity=True).sort_index()
    assert len(frame) == 1523 and frame.tmdb_id.is_unique and frame.poster_sha256.is_unique
    corrected = original.copy()
    corrected.loc['tt2531318',['budget_usd','budget_source']] = [5_000_000,'TheWrap']
    pd.testing.assert_frame_equal(corrected,frame)
    changes = original.compare(frame)
    assert list(changes.index) == ['tt2531318']
    assert original.loc['tt2531318','budget_usd'] == 5
    assert frame.loc['tt2531318','budget_usd'] == 5000000
    pd.DataFrame(dict(title=frame.loc[changes.index,'title'],before_usd=original.loc[changes.index,'budget_usd'],
        final_usd=frame.loc[changes.index,'budget_usd'],before_source='TMDB',final_source='TheWrap',
        source_as_recorded_by_team='https://web.archive.org/web/20170706233221/http://powergrid.thewrap.com/project/beatles-eight-days-week-touring-years')).to_csv(OUT/'budget_change.csv')
    audit = read('title_match_audit')
    retr = read('poster_retrieval')
    usable = retr.query("poster_status == 'usable'").set_index(KEY).sort_index()
    assert frame.poster_sha256.equals(usable.poster_sha256)
    linked = read('linked_films').set_index(KEY, verify_integrity=True)
    assert set(linked.index) == set(retr.imdb_id) == set(audit.query("match_status=='metadata_eligible'").imdb_id)
    pd.testing.assert_frame_equal(original[linked.columns], linked.loc[original.index])
    for r in read('source_manifest').iloc[:2].itertuples():
        assert hashlib.sha256((INPUT/r.file_name).read_bytes()).hexdigest() == r.sha256
    raw = openings(INPUT).set_index('opening_row_id')
    for col in ['opening_gross_usd','opening_theaters','release_year','archive_title']:
        assert linked[col].eq(linked.opening_row_id.map(raw[col])).all()
    assert frame.original_language.eq('en').all() and frame.runtime_minutes.ge(60).all()
    assert not frame.genres.str.contains('Animation').any()
    assert frame.opening_gross_usd.le(frame.domestic_millions * 1e6).all()
    checks = read('reference/box_office_spot_checks').set_index(KEY)
    assert (checks.mojo_opening_gross_usd - linked.loc[checks.index,'opening_gross_usd']).abs().le(5000).all()
    assert checks.mojo_opening_theaters.eq(linked.loc[checks.index,'opening_theaters']).all()
    assert len(checks)==29 and checks.index.is_unique
    checks['poster_available'] = checks.index.isin(frame.index)
    checks['gross_difference_usd'] = checks.mojo_opening_gross_usd - linked.loc[checks.index,'opening_gross_usd']
    checks.to_csv(OUT/'spot_check_audit.csv')
    audit.match_status.value_counts().to_csv(OUT/'link_audit.csv')
    records = []
    for key, row in frame.iterrows():
        path = INPUT / row.poster_file
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row.poster_sha256, key
        records.append({KEY:key, **poster_features(path)})
    features = pd.DataFrame(records).set_index(KEY)
    features.to_csv(OUT/'poster_features.csv')
    supplied = read('film_sample_features').set_index(KEY,verify_integrity=True).sort_index()
    baseline = supplied.loc[features.index,features.columns]
    difference = (features - baseline).abs()
    print('Maximum differences from archived feature values')
    print(difference.max())
    print('Missing status changes', (features.isna()!=baseline.isna()).sum().sum())
    difference.max().to_csv(OUT/'feature_differences.csv')
    assert (features.isna()==baseline.isna()).all().all()
    assert difference.max().max()<1e-6, 'Verify detector and image decoder versions.'
    full = frame.join(features, validate='1:1')
    full['comparable_opening_window'] = ~full.index.isin(read('window_exclusions')[KEY])
    full['four_features_available'] = full[FEATURES].notna().all(axis=1)
    full['in_common_models'] = (full.comparable_opening_window & full.four_features_available
                                & full.budget_usd.gt(0) & full.opening_gross_usd.gt(0)
                                & full.imdb_num_votes.ge(0))
    fields=full.columns.difference(features.columns)
    pd.testing.assert_frame_equal(full[fields],supplied[fields])
    full.to_csv(OUT/'recomputed_sample.csv')
    # Use the team's delivered precision for the regressions after the independent audit.
    supplied.to_csv(OUT/'film_sample_features.csv')
    validation = read('validation_ids').merge(full.reset_index()[['poster_file',KEY,'four_features_available']],on='poster_file',validate='1:1')
    validation.to_csv(OUT/'validation_key.csv',index=False)
    assert len(validation)==180 and validation.loc[validation.split=='holdout','four_features_available'].sum()==124
    validation.groupby('split').four_features_available.agg(['size','sum']).to_csv(OUT/'validation_coverage.csv')
    print('Matched rows, images, common sample:', len(linked), len(full), full.in_common_models.sum())


if __name__ == '__main__':
    rebuild()
