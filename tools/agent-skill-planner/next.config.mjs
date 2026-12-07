import { withWorkflow } from "workflow/next";

/** @type {import("next").NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
};

export default withWorkflow(nextConfig);
