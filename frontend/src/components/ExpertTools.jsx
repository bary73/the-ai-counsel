import { useState } from 'react';
import { api } from '../api';
import './ExpertTools.css';

export function isExpert(members, chair) {
    const bare = id => (id || '').replace(/^openrouter:/, '');
    const selected = (members || []).map(bare);
    return bare(chair) === 'anthropic/claude-opus-5.6' && selected.length === 3 &&
        ['anthropic/claude-sonnet-5.6', 'google/gemini-4-neon', 'moonshotai/kimi-k3.2-flash']
            .every(model => selected.includes(model));
}

export default function ExpertTools({ phrase, setPhrase, insert, ready }) {
    const [dataset, setDataset] = useState('barnet_network');
    const [query, setQuery] = useState('');
    const [preview, setPreview] = useState('');
    const [busy, setBusy] = useState(false);
    const [status, setStatus] = useState('');
    async function recall() {
        setBusy(true);
        setPreview('');
        setStatus('Szukam w pamięci…');
        try {
            const result = await api.brainPreview(query.trim(), dataset);
            setPreview(result.text || '');
            setStatus(result.text ? 'Usuń dane poufne i zostaw tylko potrzebne fragmenty.' : 'Brak wyników.');
        } catch {
            setStatus('Brak połączenia z BARNET Brain. Sprawdź usługę brain-reader.');
        } finally {
            setBusy(false);
        }
    }
    return <section className="expert-tools">
        <strong>EXPERT · 3 uczestników · krytyk Gemini 4 Carbon · moderator Claude Opus 5.6</strong>
        {!ready ? <p>Wybierz pełną dyskusję, tryb swobodny i jedną rundę.</p> :
            <details>
                <summary>Źródła i BARNET Brain · do 8 płatnych wywołań rady</summary>
                <p>Dokumentacja CCR2216, EdgeRouter Infinity i BIRD jest pobierana według tematu.
                    Wyszukiwarka otrzyma tylko poniższą frazę. Nie wpisuj danych prywatnych.</p>
                <input aria-label="Publiczna fraza" value={phrase} maxLength={200}
                    placeholder="Opcjonalna publiczna fraza, np. site:rfc-editor.org RFC 7999"
                    onChange={e => setPhrase(e.target.value)} />
                <div>
                    <select aria-label="Zbiór BARNET Brain" disabled={busy} value={dataset}
                        onChange={e => { setDataset(e.target.value); setPreview(''); setStatus(''); }}>
                        {['barnet_network','barnet_servers','barnet_brain','barnet_general'].map(d =>
                            <option key={d}>{d}</option>)}
                    </select>
                    <input aria-label="Szukaj w BARNET Brain" placeholder="Szukaj w BARNET Brain"
                        disabled={busy} value={query} maxLength={240}
                        onChange={e => { setQuery(e.target.value); setPreview(''); setStatus(''); }} />
                    <button type="button" disabled={busy || query.trim().length < 3} onClick={recall}>Podgląd</button>
                </div>
                <p role="status">{status}</p>
                {preview && <>
                    <textarea aria-label="Edytuj fragment pamięci" rows={5} value={preview}
                        onChange={e => setPreview(e.target.value)} />
                    <p>Dołączony tekst trafi do historii oraz zewnętrznych modeli po wysłaniu pytania.</p>
                    <button type="button" onClick={() => {
                        insert(preview); setPreview(''); setStatus('Sprawdź treść przed wysłaniem.');
                    }}>Wstaw do pytania</button>
                </>}
            </details>}
    </section>;
}
