export default function PlaceholderPage({ title }: { title: string }) {
  return (
    <div>
      <h1 className="text-2xl font-bold">{title}</h1>
      <p className="mt-2 text-muted">این صفحه بعداً ساخته می‌شود.</p>
    </div>
  );
}