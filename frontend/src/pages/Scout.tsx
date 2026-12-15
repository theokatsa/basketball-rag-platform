import { Chat } from '../components/Chat';
import { PageHead, Segmented } from '../components/Common';
import { FindSimilar } from '../components/FindSimilar';
import { usePersisted } from '../usePersisted';

export function Scout() {
  const [tab, setTab] = usePersisted<'ask' | 'similar'>('scout-tab', 'ask');
  return (
    <>
      <PageHead title="Scout" season={tab === 'similar'} intro={tab === 'ask' ? 'Ask in plain language and watch how the answer is found. The season comes from your question.' : 'Find players with the same profile, and see where the match holds and where it does not.'}><Segmented label="Tool" value={tab} options={[['ask', 'Ask a question'], ['similar', 'Find similar']]} onChange={setTab} /></PageHead>
      {tab === 'ask' ? <Chat /> : <FindSimilar />}
    </>
  );
}
