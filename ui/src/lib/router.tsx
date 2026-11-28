import { useEffect, useState, type ComponentProps } from "react";

const current = () => window.location.hash.replace(/^#/, "") || "/cases";

/** Current hash path, e.g. "/contacts/12". Defaults to "/cases". */
export function useRoute() {
  const [path, setPath] = useState(current);
  useEffect(() => {
    const on = () => setPath(current());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return path;
}

export function navigate(path: string) {
  window.location.hash = path;
}

export function Link({ to, ...props }: Omit<ComponentProps<"a">, "href"> & { to: string }) {
  return <a href={`#${to}`} {...props} />;
}
