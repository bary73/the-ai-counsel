import { useState } from 'react';
import { api } from '../api';
import { useI18n } from '../i18n';
import './CouncilStatus.css';

const normalize = id => (id || '').replace(/^openrouter:/, '');
const isFree = id => /^(?:openrouter\/free|[\w.-]+\/[\w.-]+:free)$/.test(id);

export default function ReserveSettings({ settings, members, models, onSaved }) {
  const { t } = useI18n();
  const defaults = (settings.reserve_defaults || []).map(normalize);
  const [values, setValues] = useState(() => (settings.free_reserves ?? defaults).map(normalize));
  const [inherited, setInherited] = useState(settings.free_reserves == null);
  const [state, setState] = useState('');
  const selected = members.filter(Boolean).map(normalize);
  const choices = new Map();
  for (const model of models) {
    const id = normalize(model.id);
    if (isFree(id)) choices.set(id, model.name || id);
  }
  for (const id of [...values, ...defaults]) {
    if (id && !choices.has(id)) choices.set(id, id);
  }
  const duplicate = values[0] && values[0] === values[1];
  const overlap = values.some(id => id && selected.includes(id));
  const busy = state === 'Saving…';

  async function save() {
    setState('Saving…');
    try {
      const updated = await api.updateSettings({free_reserves: inherited ? null :
        values.filter(Boolean).map(id => 'openrouter:' + id)});
      onSaved(updated.free_reserves);
      setValues((updated.free_reserves ?? defaults).map(normalize));
      setState('Saved');
    } catch {
      setState('Failed to save settings');
    }
  }

  return <section className="reserve-settings">
    <h3>{t('Reserve models')}</h3>
    <p>{t('Only free OpenRouter councils use these models. If fewer than two members answer, reserves receive the prompt one at a time. A solo council needs one answer.')}</p>
    <label><input type="checkbox" checked={inherited} disabled={busy}
      onChange={e => {
        setInherited(e.target.checked);
        if (e.target.checked) setValues(defaults);
        setState('');
      }} /> {t('Use server defaults')}</label>
    {[0, 1].map(i => <label key={i} className="reserve-picker">
      {t('Reserve {number}', {number:i+1})}
      <select className="select-input" disabled={busy || inherited} value={values[i] || ''}
        onChange={e => {
          const next = [...values];
          next[i] = e.target.value;
          setValues(next);
          setState('');
        }}>
        <option value="">{t('Off')}</option>
        {[...choices].map(([id,name]) => <option key={id} value={id}
          disabled={selected.includes(id) || values[1-i] === id}>{name}{selected.includes(id) ? ' · '+t('Already a member') : ''}</option>)}
      </select>
    </label>)}
    {duplicate && <p role="alert">{t('Choose two different reserves.')}</p>}
    {overlap && <p role="alert">{t('A reserve in the main lineup will be skipped.')}</p>}
    {!selected.every(isFree) && <p role="alert">{t('Reserves are inactive for this mixed lineup.')}</p>}
    <button type="button" className="reserve-save" disabled={!!duplicate || busy} onClick={save}>{t('Save reserves')}</button>
    <span role="status">{state && t(state)}</span>
  </section>;
}
