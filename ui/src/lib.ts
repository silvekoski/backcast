import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

/** URL of a file in public/, relative to the page, so the build works under any base path. */
export const asset = (path: string) => `${import.meta.env.BASE_URL}${path}`;
