import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import '@fontsource-variable/archivo/wdth.css'
import './styles.css'
import { App } from './app/App'
import { demoService } from './demo/service'

const client = new QueryClient({ defaultOptions: { queries: { staleTime: 60000, retry: false } } })
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <App service={demoService} />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
