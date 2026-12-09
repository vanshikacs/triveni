import { useInterface, words } from '../lib/interface';
import { pathFor, type Ticket } from '../lib/live';

export type FeaturedCase = Ticket & { slug: string; title: string };

type Props = {
  scenes: FeaturedCase[];
  selected?: string;
  busy: boolean;
  openDesk: (scene: FeaturedCase) => void;
  openReceipt: (scene: FeaturedCase) => void;
};

export default function JuryCases({ scenes, selected, busy, openDesk, openReceipt }: Props) {
  const { locale, staff } = useInterface();
  const t = (en: string, hi: string) => words(locale, en, hi);
  const items = selected ? scenes.filter(s => pathFor(s) === '/cases/' + selected) : scenes;
  if (!items.length) return null;
  return <section className="jury-cases" aria-label={t('Jury cases', 'जूरी के मामले')}>
    <div className="jury-case-heading">
      <h2>{selected ? items[0].title : t('Five jury cases', 'जूरी के पाँच मामले')}</h2>
      {selected && <a href={staff ? '#overview' : '#home'}>{t('All five cases', 'सभी पाँच मामले')}</a>}
    </div>
    <ul>{items.map(scene => <li key={scene.slug}>
      {!selected && <strong>{scene.title}</strong>}
      <div>
        <button onClick={() => openReceipt(scene)}>{t('Citizen receipt', 'नागरिक रसीद')}</button>
        <button disabled={busy} onClick={() => openDesk(scene)}>{t('Staff case', 'विभागीय मामला')}</button>
      </div>
    </li>)}</ul>
    {!selected && <nav aria-label={t('Jury rankings', 'जूरी रैंकिंग')}>
      <a href="#samman/contributions">{t('Jan Samman', 'जन सम्मान')}</a>
      <a href="#samman/citizens">{t('Citizen rankings', 'नागरिक रैंकिंग')}</a>
      <a href={staff ? '#performance' : '#samman/departments'}>{t('Department performance', 'विभागीय प्रदर्शन')}</a>
    </nav>}
  </section>;
}
