import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Home from "./pages/Home";
import Screener from "./pages/Screener";
import StockDetail from "./pages/StockDetail";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/screener" element={<Screener />} />
        <Route path="/screener/:category" element={<Screener />} />
        <Route path="/stock/:ticker" element={<StockDetail />} />
      </Routes>
    </Layout>
  );
}