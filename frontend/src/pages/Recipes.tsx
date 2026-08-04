import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'

import { Link } from 'react-router-dom'

import { Pencil, Trash2, FileEdit, Layers, Wrench } from 'lucide-react'

import { api } from '../services/api'

import { Panel, StatusBadge, LoadingSpinner, Button } from '../components/ui'

import { usePermissions } from '../hooks/usePermissions'



export default function RecipesPage() {

  const { isAdmin } = usePermissions()

  const queryClient = useQueryClient()



  const { data: recipes, isLoading } = useQuery({ queryKey: ['recipes'], queryFn: api.getRecipes })



  const deleteMutation = useMutation({
    mutationFn: (recipeId: number) => api.deleteRecipe(recipeId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['recipes'] }),
    onError: (err: Error) => alert(`Erro ao excluir: ${err.message}`),
  })



  const handleDelete = (recipe: any) => {

    if (!confirm(`Excluir a receita "${recipe.name}"? Esta ação não pode ser desfeita.`)) return

    deleteMutation.mutate(recipe.id)

  }



  if (isLoading) return <LoadingSpinner />



  return (

    <div className="p-6 space-y-6">

      <div className="flex items-center justify-between">

        <div>

          <h1 className="text-2xl font-bold">Receitas</h1>

          <p className="text-pcb-text-secondary text-sm">

            {isAdmin

              ? 'Gerencie produtos, ROIs e pipelines de inspeção'

              : 'Visualização das receitas de inspeção (somente leitura)'}

          </p>

        </div>

        {isAdmin && (

          <Link to="/recipes/new"

            className="inline-flex items-center gap-2 px-4 py-2 bg-pcb-green text-white rounded-lg text-sm font-medium hover:bg-pcb-green/90">

            + Cadastrar Nova Placa

          </Link>

        )}

      </div>



      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">

        {recipes?.map((recipe: any) => (

          <Panel key={recipe.id} title={recipe.name}>

            <div className="space-y-3">

              <div className="flex items-center justify-between text-sm">

                <span className="text-pcb-text-secondary">Produto</span>

                <span>{recipe.product_name}</span>

              </div>

              <div className="flex items-center justify-between text-sm">

                <span className="text-pcb-text-secondary">Status</span>

                <StatusBadge status={recipe.is_active ? 'OK' : 'IGNORED'} />

              </div>

              <div className="flex items-center justify-between text-sm">

                <span className="text-pcb-text-secondary">Versão</span>

                <span>{recipe.current_version?.version || '—'}</span>

              </div>



              {recipe.current_version?.rois && (

                <div className="border-t border-pcb-border pt-3 space-y-2">

                  <p className="text-xs text-pcb-text-secondary uppercase flex items-center gap-1">

                    <Layers className="w-3 h-3" /> ROIs ({recipe.current_version.rois.length})

                  </p>

                  {recipe.current_version.rois.map((roi: any) => (

                    <div key={roi.id} className="flex items-center justify-between text-sm py-1">

                      <div className="flex items-center gap-2">

                        <div className="w-3 h-3 rounded" style={{ backgroundColor: roi.color }} />

                        <span>{roi.name}</span>

                        <span className="text-pcb-text-secondary text-xs">{roi.designator}</span>

                      </div>

                      <span className="text-xs text-pcb-text-secondary flex items-center gap-1">

                        <Wrench className="w-3 h-3" />{roi.tools?.length || 0}

                      </span>

                    </div>

                  ))}

                </div>

              )}



              {isAdmin && (

                <div className="border-t border-pcb-border pt-3 flex gap-2">

                  <Link to={`/recipes/${recipe.id}/edit`} className="flex-1">

                    <Button variant="secondary" size="sm" className="w-full" icon={<Pencil className="w-4 h-4" />}>

                      Editar

                    </Button>

                  </Link>

                  <Button

                    variant="danger"

                    size="sm"

                    className="flex-1"

                    icon={<Trash2 className="w-4 h-4" />}

                    disabled={deleteMutation.isPending}

                    onClick={() => handleDelete(recipe)}

                  >

                    Excluir

                  </Button>

                </div>

              )}

            </div>

          </Panel>

        ))}



        {(!recipes || recipes.length === 0) && (

          <div className="col-span-3 text-center py-12 text-pcb-text-secondary">

            <FileEdit className="w-12 h-12 mx-auto mb-2 opacity-50" />

            <p>Nenhuma receita cadastrada.</p>

            {isAdmin && (

              <Link to="/recipes/new" className="text-pcb-green text-sm mt-2 inline-block hover:underline">

                Cadastrar primeira placa →

              </Link>

            )}

          </div>

        )}

      </div>

    </div>

  )

}

