import { modelHref, type ModelIdentity } from "@/lib/models";

export function ModelLink({ model, className }: {
  model: Pick<ModelIdentity, "slug" | "name">;
  className?: string;
}) {
  return <a className={className ? `model-link ${className}` : "model-link"} href={modelHref(model)}>{model.name}</a>;
}
