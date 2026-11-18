import { Workspace } from "@/components/workspace";
import { notFound } from "next/navigation";

export default async function Page({
  params,
}: {
  params: Promise<{ section?: string[] }>;
}) {
  const { section = [] } = await params;
  if (
    section.length > 1 ||
    (section.length === 1 &&
      !["overview", "expenses", "reports", "chat"].includes(section[0]))
  ) {
    notFound();
  }
  return <Workspace />;
}
