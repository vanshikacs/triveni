import Geography from './Geography';
export default function Locations({ chosen, exercise = false }: { chosen?: string; exercise?: boolean }) {
  return (
    <section className="citizen-page workspace-page">
      <Geography initial={chosen} exercise={exercise} />
    </section>
  );
}
