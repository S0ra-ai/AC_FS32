import { defineConfig } from "vite";
import uni from "@dcloudio/vite-plugin-uni";
import { fileURLToPath } from "url";

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [uni()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  optimizeDeps: {
    // Pre-bundle dependencies to improve startup performance
    include: ["ant-design-mobile", "echarts"],
  },
  build: {
    target: "esnext",
    minify: "terser",
    reportCompressedSize: true,
    rollupOptions: {
      // Avoid treating ant-design-mobile as an external module
      external: [],
      output: {
        // Code splitting configuration for better caching and loading
        manualChunks: (id) => {
          // Split echarts into its own chunk for better tree-shaking
          if (id.includes("echarts")) {
            return "echarts";
          }
          // Split ant-design-mobile into its own chunk
          if (id.includes("ant-design-mobile")) {
            return "antd-mobile";
          }
          // Split pinia store
          if (id.includes("pinia")) {
            return "pinia-store";
          }
        },
        // Generate chunk files with meaningful names
        chunkFileNames: "chunks/[name]-[hash].js",
        entryFileNames: "[name]-[hash].js",
      },
      // Optimize tree-shaking for ECharts and other libraries
      treeshake: {
        moduleSideEffects: false,
        propertyReadSideEffects: false,
      },
    },
    // Chunk size warnings (in KB)
    chunkSizeWarningLimit: 1000,
  },
});
