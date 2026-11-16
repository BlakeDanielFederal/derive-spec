Rails.application.routes.draw do
  root "home#index"
  get "about", to: "pages#about"
  get "/health", to: "ops#health"
  resources :orders do
    member do
      post :cancel
    end
  end
  namespace :admin do
    resources :users, only: [:index]
  end
  match "legacy/*path", to: "legacy#show", via: :all
  get "x" => "y#z"
end
