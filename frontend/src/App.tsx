import { useBIStore } from './store/useBIStore'
import MainLayout from './components/MainLayout'
import ModuleSelector from './modules/selector/ModuleSelector'
import SalesDashboard from './modules/sales/SalesDashboard'
import PurchasesDashboard from './modules/purchases/PurchasesDashboard'

function App() {
  const { activeModule } = useBIStore()

  // High-level orchestration (Software Architecture 5.1)

  if (activeModule === 'selector') {
    return <ModuleSelector />
  }

  return (
    <MainLayout>
      {activeModule === 'sales' && <SalesDashboard />}
      {activeModule === 'purchases' && <PurchasesDashboard />}
    </MainLayout>
  )
}

export default App
