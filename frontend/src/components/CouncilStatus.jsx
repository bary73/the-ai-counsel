import { useEffect, useState } from 'react';
import { useI18n } from '../i18n';
import './CouncilStatus.css';

const shortName = id => id.replace(/^openrouter:/, '').split('/').pop().replace(/:free$/, '');

export default function CouncilStatus({ rows = [], reviews = [], reviewing, plan, running, members, chair, verdict, pending }) {
  const { t } = useI18n();
  const [now, setNow] = useState(() => Math.floor(Date.now()/1000));
  const until = Math.max(0, ...[...rows, ...reviews].map(r => r.retry_at || 0));
  useEffect(() => {
    if (until <= Date.now()/1000) return;
    const timer = setInterval(() => {
      const timestamp = Math.floor(Date.now()/1000);
      setNow(timestamp);
      if (timestamp >= until) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [until]);

  const byModel = new Map(rows.map(r => [r.model, r]));
  const reserves = new Set([...(plan?.reserves || []), ...rows.filter(r => r.reserve).map(r => r.model)]);
  const primary = new Set([...(plan?.members || (running ? members : [])), ...byModel.keys()]);
  const cards = (ids, backup) => [...ids].filter(Boolean).map((id,i) => {
    const row = byModel.get(id);
    const review = reviews.find(r => r.model === id);
    const result = review || row;
    const seconds = Math.max(0, (result?.retry_at || 0) - now);
    let status = 'idle', label = backup ? t('Standby') : t('No response');
    if (result?.error) {
      status = seconds ? 'paused' : 'failed';
      label = seconds ? t('Retry possible in {seconds}s', {seconds}) :
        result.retry_at ? t('Limit · retry possible') : t(review ? 'Review failed' : 'Failed');
    } else if (review) {
      status = 'ok';
      label = t('Review received');
    } else if (row && reviewing && rows.filter(r => !r.error).length > 1) {
      status = 'running';
      label = t('Reviewing answers');
    } else if (row) {
      status = 'ok';
      label = t('Response received');
    } else if (running && (!backup || plan?.active === id)) {
      status = 'running';
      label = t('Waiting for response');
    } else if (backup && !running) {
      label = t('Not used');
    }
    return <div key={id} className={'run-card '+status} title={id}>
      <small>{t(backup ? 'Reserve {number}' : 'Member #{number}', {number:i+1})}</small>
      <strong>{shortName(id)}</strong>
      <span>{status === 'ok' ? '✓ ' : status === 'failed' ? '✕ ' : '● '}{label}</span>
    </div>;
  });
  return <div className="run-status">
    <div className="run-cards">
      {cards([...primary].filter(id => !reserves.has(id)), false)}
      {chair && <div className={'run-card moderator '+(verdict?.error ? 'failed' : '')}>
        <small>{t('Chairman')}</small><strong>{shortName(verdict?.model || chair)}</strong>
        <span>{verdict?.error ? t('Failed') : verdict ? t('Completed') : pending ? t('Verdict pending...') : t('No verdict')}</span>
      </div>}
    </div>
    {!!reserves.size && <><h4>{t('Reserve models')}</h4><div className="run-cards">{cards(reserves, true)}</div></>}
  </div>;
}
