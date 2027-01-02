import { Workspace } from "@/components/workspace";

// Known sections are prerendered so links can prefetch them; anything else is a 404.
export const dynamicParams = false;
export function generateStaticParams() {
  return [[], ["overview"], ["expenses"], ["payments"], ["reports"], ["chat"]].map(
    (section) => ({ section }),
  );
}

export default function Page() {
  return <Workspace />;
}
