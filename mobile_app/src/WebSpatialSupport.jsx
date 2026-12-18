import { useSpatialReady } from '@webspatial/react-sdk'

export default function WebSpatialSupport({ children }) {
  const spatialReady = useSpatialReady()

  return (
    <div className="spatial-root" data-webspatial-ready={spatialReady}>
      {children}
    </div>
  )
}
